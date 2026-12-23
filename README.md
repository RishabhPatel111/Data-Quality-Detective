# Data Quality Detective

A responsive Flask application for reviewing CSV and Excel datasets, understanding common data-quality issues, and creating a cleaned copy without changing the original upload.

## Features

- CSV, XLSX and XLS upload (16 MB maximum)
- Dataset overview, column profile and first-record preview
- Missing-value, duplicate, whitespace, capitalisation and potential IQR-outlier checks
- Explainable quality score across completeness, uniqueness, validity and consistency
- Dataset-driven charts (missing values, unique/duplicate rows and numeric histograms)
- Optional, user-selected cleaning operations
- Downloadable cleaned CSV or Excel workbook (matching the uploaded format) and PDF quality report
- SQLite analysis history
- Realistic Indian-context sample datasets
- Basic automated tests

## Run locally

Python 3.10 or newer is recommended.

1. Extract the ZIP and open the `Data-Quality-Detective` folder in VS Code.
2. Create and activate a virtual environment:

   **Windows**
   ```bash
   py -m venv .venv
   .venv\\Scripts\\activate
   ```

   **macOS / Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
4. Start the application:
   ```bash
   python app.py
   ```
5. Open `http://127.0.0.1:5000` in your browser.

The SQLite database is created automatically as `data_quality.db` on first run.

## Run tests

```bash
python -m pytest -q
```

## Quality score

The overall score is a weighted summary of four independently reported dimensions:

- Completeness: 35% — percentage of cells that are populated.
- Uniqueness: 25% — percentage of records not identified as repeated records or duplicate identifiers.
- Validity: 20% — affected-record penalty for recognisable invalid values, including non-numeric entries in numeric-like columns, ages outside 0–120, negative amounts in fee/salary/amount fields, and unparseable values in date-named columns.
- Consistency: 20% — affected-record penalty for leading/trailing whitespace and category spelling/capitalisation variants.

For uniqueness, likely repeated entities are compared after excluding columns whose names clearly identify them as IDs. This is a review signal, not proof that two records are duplicates. Validity and consistency penalties are based on the share of records affected; validity findings use a 1.5× severity multiplier. A record affected by multiple checks within the same dimension is counted once for that dimension. The weighted result is rounded to a whole number.

Potential statistical outliers are shown separately and are not automatically penalised: an unusual value may be legitimate. The score is an explainable screening indicator, not a universal measure of correctness. Domain-specific rules still require knowledge of the dataset.

## Data handling and limitations

- Uploaded files are stored in `uploads/` while the local app is running so the cleaning action can use the original. They are not modified by cleaning.
- Generated cleaned CSV/Excel files and PDF reports are stored in `outputs/`.
- This is intended as a local single-user portfolio application, not a public multi-user deployment. Do not expose the development server to the public internet.
- The charts use Chart.js from a CDN, so an internet connection is needed for chart rendering. The rest of the application runs locally.
- The application intentionally does not guess business-specific validity rules or silently delete outliers.

## Folder structure

```text
Data-Quality-Detective/
├── app.py
├── analysis/
├── cleaning/
├── database/
├── reports/
├── templates/
├── static/
├── uploads/
├── outputs/
├── sample_data/
└── tests/
```

## Understanding the code (beginner guide)

You do not need to understand every line at once. Start with these files in this order:

1. `app.py` — receives the uploaded file, calls the analysis code and sends results to the website.
2. `analysis/data_quality.py` — contains the main checks. It is organised into numbered sections: missing values, invalid values, consistency, duplicates, outliers and score calculation.
3. `analysis/quality_score.py` — contains the four score weights and the simple score formulas.
4. `cleaning/cleaner.py` — makes a copy of the dataset and applies only the cleaning actions selected by the user.
5. `database/db_manager.py` — saves and reads analysis history using SQLite.
6. `reports/pdf_report.py` — creates the downloadable PDF report.
7. `templates/index.html`, `static/style.css` and `static/script.js` — define the page, its appearance and browser interactions.

### Main Pandas functions used

- `data.isna().sum()` counts missing values.
- `data.duplicated().sum()` counts repeated rows.
- `data.drop_duplicates()` removes repeated rows from a cleaned copy.
- `data.select_dtypes(include="number")` selects numeric columns.
- `data.describe()` can show basic statistics for numeric data.
- `pd.to_numeric(..., errors="coerce")` tries to convert values to numbers; values that cannot be converted become missing values for checking.

The analysis uses clear rule-based checks, not an AI model. Potential outliers are flagged for human review rather than automatically called errors.
