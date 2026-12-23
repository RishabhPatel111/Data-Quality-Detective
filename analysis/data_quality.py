"""Simple, rule-based data quality checks using Pandas."""

import re
import numpy as np
import pandas as pd

from .quality_score import SCORE_WEIGHTS, dimension_score, weighted_quality_score


def get_column_type(column):
    """Return a readable type name for a dataset column."""
    if pd.api.types.is_numeric_dtype(column):
        return "Numeric"
    if pd.api.types.is_datetime64_any_dtype(column):
        return "Date / time"
    return "Text / category"


def is_id_column(name):
    """Avoid treating different IDs as duplicate people or records."""
    clean_name = re.sub(r"[^a-z0-9]", "", str(name).lower())
    return clean_name == "id" or clean_name.endswith("id")


def find_outliers(data):
    """Find possible numeric outliers using the IQR rule."""
    results = []
    for name in data.select_dtypes(include="number").columns:
        values = data[name].dropna()
        if len(values) < 4:
            continue

        first_quartile = values.quantile(0.25)
        third_quartile = values.quantile(0.75)
        iqr = third_quartile - first_quartile
        if iqr == 0:
            continue

        low_limit = first_quartile - 1.5 * iqr
        high_limit = third_quartile + 1.5 * iqr
        unusual = values[(values < low_limit) | (values > high_limit)]

        results.append({
            "column": str(name),
            "count": int(len(unusual)),
            "lower_fence": round(float(low_limit), 3),
            "upper_fence": round(float(high_limit), 3),
            "values": [round(float(value), 3) for value in unusual.head(100)]
        })
    return results


def analyze_dataset(data):
    """Check missing, duplicate, invalid and inconsistent data."""
    rows, columns = data.shape
    if rows == 0 or columns == 0:
        raise ValueError("The dataset must contain at least one row and one column.")

    issues = []
    column_details = []
    validity_rows = set()
    consistency_rows = set()

    # 1. Check every column.
    for name in data.columns:
        column = data[name]
        missing = int(column.isna().sum())
        values = column.dropna()

        column_details.append({
            "name": str(name),
            "type": get_column_type(column),
            "missing": missing,
            "unique": int(column.nunique()),
            "non_empty": int(len(values))
        })

        if missing:
            issues.append({
                "type": "Missing values",
                "severity": "High" if missing / rows >= 0.2 else "Medium",
                "column": str(name),
                "count": missing,
                "detail": f"{missing} of {rows} rows have no value.",
                "recommendation": "Review whether to fill the value or leave it blank."
            })

        if values.empty:
            continue

        # 2. Check numeric-looking columns for values that are not numbers.
        number_values = pd.to_numeric(values, errors="coerce")
        number_ratio = number_values.notna().mean()
        if not pd.api.types.is_numeric_dtype(column) and number_ratio >= 0.7:
            bad_numbers = number_values.isna()
            if bad_numbers.any():
                validity_rows.update(values.index[bad_numbers])
                issues.append({
                    "type": "Invalid numeric values", "severity": "High",
                    "column": str(name), "count": int(bad_numbers.sum()),
                    "detail": "Some values in this column are not valid numbers.",
                    "recommendation": "Correct the values after checking the original data."
                })

        # 3. Check common fields such as age, fee and date.
        lower_name = str(name).lower()
        if "age" in lower_name:
            numbers = pd.to_numeric(column, errors="coerce")
            invalid = numbers.notna() & ((numbers < 0) | (numbers > 120))
            if invalid.any():
                validity_rows.update(data.index[invalid])
                issues.append({
                    "type": "Out-of-range values", "severity": "High",
                    "column": str(name), "count": int(invalid.sum()),
                    "detail": "Age values should normally be between 0 and 120.",
                    "recommendation": "Check these ages against the original records."
                })
        elif any(word in lower_name for word in ["fee", "salary", "income", "amount", "price", "cost"]):
            numbers = pd.to_numeric(column, errors="coerce")
            invalid = numbers < 0
            if invalid.any():
                validity_rows.update(data.index[invalid])
                issues.append({
                    "type": "Negative amount", "severity": "High",
                    "column": str(name), "count": int(invalid.sum()),
                    "detail": "This field contains negative amounts.",
                    "recommendation": "Check whether each negative amount is valid."
                })

        if any(word in lower_name for word in ["date", "dob", "timestamp"]):
            dates = pd.to_datetime(column, errors="coerce", dayfirst=True, format="mixed")
            invalid = column.notna() & dates.isna()
            if invalid.any():
                validity_rows.update(data.index[invalid])
                issues.append({
                    "type": "Invalid date values", "severity": "High",
                    "column": str(name), "count": int(invalid.sum()),
                    "detail": "Some values could not be read as dates.",
                    "recommendation": "Use a consistent date format and correct invalid dates."
                })

        # 4. Check extra spaces and inconsistent capitalisation.
        if column.dtype == "object" or pd.api.types.is_string_dtype(column):
            text_values = values.astype(str)
            trimmed = text_values.str.strip()
            extra_spaces = text_values != trimmed
            # Values with the same lowercase spelling are treated as one category.
            # Only count casing when the column has repeated categories with mixed casing.
            mixed_case = False
            for _, group in pd.DataFrame({"lower": trimmed.str.lower(), "text": trimmed}).groupby("lower"):
                if group["text"].nunique() > 1:
                    mixed_case = True
                    break
            inconsistent_case = pd.Series(False, index=values.index)
            if mixed_case:
                for _, group in pd.DataFrame({"lower": trimmed.str.lower(), "text": trimmed}).groupby("lower"):
                    if group["text"].nunique() > 1:
                        most_common = group["text"].value_counts().index[0]
                        inconsistent_case.loc[group.index] = group["text"] != most_common

            changed = extra_spaces | inconsistent_case
            consistency_rows.update(values.index[changed])
            if extra_spaces.any():
                issues.append({
                    "type": "Extra whitespace", "severity": "Low", "column": str(name),
                    "count": int(extra_spaces.sum()),
                    "detail": "Some values contain spaces at the beginning or end.",
                    "recommendation": "Remove unnecessary spaces after reviewing the values."
                })
            if inconsistent_case.any():
                issues.append({
                    "type": "Inconsistent capitalisation", "severity": "Low", "column": str(name),
                    "count": int(inconsistent_case.sum()),
                    "detail": "Some category values use different capitalisation.",
                    "recommendation": "Standardise category spelling where appropriate."
                })

    # 5. Find duplicate rows. Ignore ID columns for the likely-duplicate check.
    id_columns = [name for name in data.columns if is_id_column(name)]
    compare_columns = [name for name in data.columns if name not in id_columns]
    comparable = data[compare_columns].copy()
    for name in comparable.columns:
        if pd.api.types.is_string_dtype(comparable[name].dtype):
            comparable[name] = comparable[name].astype(str).str.strip().str.lower()

    duplicate_rows = int(comparable.duplicated().sum()) if len(compare_columns) else 0
    duplicate_indexes = set(data.index[comparable.duplicated(keep="first")])
    if duplicate_rows:
        issues.append({
            "type": "Potential duplicate records", "severity": "Medium", "column": "Non-ID columns",
            "count": duplicate_rows,
            "detail": "Some records repeat another record when ID columns are ignored.",
            "recommendation": "Review matching records before removing them."
        })

    # 6. Find potential outliers. These are warnings, not automatic errors.
    outliers = find_outliers(data)
    for item in outliers:
        if item["count"]:
            issues.append({
                "type": "Potential outliers", "severity": "Review",
                "column": item["column"], "count": item["count"],
                "detail": f"{item['count']} values are outside the usual IQR range.",
                "recommendation": "Check these values. An unusual value is not always wrong."
            })

    # 7. Calculate the four quality scores.
    missing_total = int(data.isna().sum().sum())
    completeness = round(100 * (1 - missing_total / (rows * columns)), 1)
    uniqueness = dimension_score(rows, len(duplicate_indexes))
    validity = dimension_score(rows, len(validity_rows), severity=1.5)
    consistency = dimension_score(rows, len(consistency_rows))

    dimensions = {
        "completeness": completeness,
        "uniqueness": uniqueness,
        "validity": validity,
        "consistency": consistency
    }
    overall = weighted_quality_score(dimensions)

    # 8. Prepare chart and preview data for the website.
    missing_chart = [
        {"column": str(name), "count": int(data[name].isna().sum())}
        for name in data.columns if data[name].isna().any()
    ]
    if not missing_chart:
        missing_chart = [{"column": "No missing values", "count": 0}]

    distributions = {}
    for name in data.select_dtypes(include="number").columns[:5]:
        values = data[name].dropna()
        if len(values):
            counts, edges = np.histogram(values, bins=min(10, max(3, int(len(values) ** 0.5))))
            distributions[str(name)] = {
                "labels": [f"{edges[i]:.1f}–{edges[i + 1]:.1f}" for i in range(len(edges) - 1)],
                "counts": [int(value) for value in counts]
            }

    preview = data.head(8).astype(object)
    preview = preview.where(pd.notna(preview), "")
    preview_rows = preview.astype(str).values.tolist()
    return {
        "overview": {
            "rows": int(rows), "columns": int(columns),
            "missing_cells": missing_total, "duplicate_rows": duplicate_rows,
            "numeric_columns": int(len(data.select_dtypes(include="number").columns)),
            "text_columns": int(columns - len(data.select_dtypes(include="number").columns))
        },
        "score": {
            "overall": overall, "dimensions": dimensions,
            "weights": {name: int(weight * 100) for name, weight in SCORE_WEIGHTS.items()}
        },
        "columns": column_details,
        "issues": issues,
        "preview": {"headers": [str(name) for name in data.columns], "rows": preview_rows},
        "charts": {
            "missing": missing_chart,
            "records": {"unique": int(rows - duplicate_rows), "duplicate": duplicate_rows},
            "distributions": distributions,
            "outliers": outliers
        }
    }
