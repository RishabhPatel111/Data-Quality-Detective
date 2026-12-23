import pandas as pd


def clean_dataset(df: pd.DataFrame, operations: dict):
    """Apply only explicitly selected operations to a copy of the uploaded data."""
    cleaned = df.copy()
    summary = []

    if operations.get("trim_whitespace"):
        changed = 0
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            before = cleaned[col].copy()
            cleaned[col] = cleaned[col].map(lambda x: x.strip() if isinstance(x, str) else x)
            changed += int((before.fillna("\0") != cleaned[col].fillna("\0")).sum())
        summary.append(f"Trimmed surrounding spaces in {changed} cell(s).")

    if operations.get("remove_duplicates"):
        before = len(cleaned)
        cleaned = cleaned.drop_duplicates()
        summary.append(f"Removed {before - len(cleaned)} duplicate row(s).")

    fill_method = operations.get("fill_missing")
    if fill_method == "median":
        for col in cleaned.select_dtypes(include="number").columns:
            if cleaned[col].isna().any():
                cleaned[col] = cleaned[col].fillna(cleaned[col].median())
        summary.append("Filled missing numeric values with each column's median.")
    elif fill_method == "mode":
        for col in cleaned.columns:
            if cleaned[col].isna().any() and not cleaned[col].mode(dropna=True).empty:
                cleaned[col] = cleaned[col].fillna(cleaned[col].mode(dropna=True).iloc[0])
        summary.append("Filled missing values with each column's most frequent value where available.")
    elif fill_method == "drop_rows":
        before = len(cleaned)
        cleaned = cleaned.dropna()
        summary.append(f"Removed {before - len(cleaned)} row(s) containing missing values.")

    return cleaned, summary or ["No cleaning operations were selected."]
