"""Reusable IQR outlier helper used by analysis and tests."""
import pandas as pd


def find_iqr_outliers(series: pd.Series):
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) < 4:
        return []
    q1, q3 = values.quantile(.25), values.quantile(.75)
    iqr = q3 - q1
    if iqr == 0:
        return []
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return values[(values < low) | (values > high)].tolist()
