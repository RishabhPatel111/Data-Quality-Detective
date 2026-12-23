from pathlib import Path
from uuid import uuid4
from datetime import datetime
import os

import pandas as pd
from flask import Flask, render_template, request, jsonify, send_file, abort
from werkzeug.utils import secure_filename

from analysis.data_quality import analyze_dataset
from cleaning.cleaner import clean_dataset
from database.db_manager import init_db, save_analysis, get_history, get_analysis
from reports.pdf_report import create_pdf_report

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_FILE_SIZE = 16 * 1024 * 1024

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE
app.config["JSON_SORT_KEYS"] = False
init_db()


def read_dataset(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        # utf-8-sig handles common Excel CSV exports; latin-1 is a safe fallback.
        try:
            return pd.read_csv(path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(path, encoding="latin-1")
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("Please upload a CSV or Excel file.")


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "File is too large. The maximum upload size is 16 MB."}), 413


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/api/analyze")
def analyze():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Choose a CSV or Excel file first."}), 400

    original_name = secure_filename(uploaded.filename)
    suffix = Path(original_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Unsupported file type. Please use CSV, XLSX or XLS."}), 400

    stored_name = f"{uuid4().hex}{suffix}"
    source_path = UPLOAD_DIR / stored_name
    uploaded.save(source_path)

    try:
        df = read_dataset(source_path)
        if df.empty:
            raise ValueError("The uploaded file has no data rows.")
        if len(df.columns) == 0:
            raise ValueError("The uploaded file has no columns.")
        if len(df.columns) > 200:
            raise ValueError("This project supports up to 200 columns per dataset.")
        if len(df) > 100_000:
            raise ValueError("This project supports up to 100,000 rows per dataset.")

        result = analyze_dataset(df)
        analysis_id = save_analysis(
            filename=original_name,
            row_count=len(df),
            column_count=len(df.columns),
            score=result["score"]["overall"],
            result=result,
        )
        # Keep source available only for the current browser session via opaque id.
        app.config.setdefault("sources", {})[analysis_id] = str(source_path)
        result["analysis_id"] = analysis_id
        result["filename"] = original_name
        return jsonify(result)
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError, ImportError) as exc:
        source_path.unlink(missing_ok=True)
        return jsonify({"error": str(exc) or "The file could not be read."}), 400
    except Exception:
        source_path.unlink(missing_ok=True)
        app.logger.exception("Dataset analysis failed")
        return jsonify({"error": "We couldn't analyse this file. Check that it is a valid CSV or Excel dataset."}), 500


@app.post("/api/clean/<int:analysis_id>")
def clean(analysis_id):
    payload = request.get_json(silent=True) or {}
    options = payload.get("operations", {})
    source = app.config.get("sources", {}).get(analysis_id)
    if not source or not Path(source).is_file():
        return jsonify({"error": "The original upload is no longer available. Please upload the dataset again."}), 404

    try:
        df = read_dataset(Path(source))
        cleaned, summary = clean_dataset(df, options)
        output_id = uuid4().hex
        source_suffix = Path(source).suffix.lower()
        if source_suffix in {".xlsx", ".xls"}:
            output_extension = ".xlsx"
            output_path = OUTPUT_DIR / f"cleaned_{output_id}{output_extension}"
            cleaned.to_excel(output_path, index=False)
        else:
            output_extension = ".csv"
            output_path = OUTPUT_DIR / f"cleaned_{output_id}{output_extension}"
            cleaned.to_csv(output_path, index=False, encoding="utf-8-sig")
        return jsonify({
            "download_url": f"/download/{output_id}",
            "download_name": f"cleaned_dataset{output_extension}",
            "rows_before": len(df),
            "rows_after": len(cleaned),
            "summary": summary,
            "message": "A cleaned copy is ready. Your original upload has not been changed."
        })
    except Exception:
        app.logger.exception("Cleaning failed")
        return jsonify({"error": "Cleaning could not be completed. Please review the selected operations."}), 500


@app.get("/download/<output_id>")
def download(output_id):
    if not output_id.isalnum() or len(output_id) != 32:
        abort(404)
    csv_path = OUTPUT_DIR / f"cleaned_{output_id}.csv"
    excel_path = OUTPUT_DIR / f"cleaned_{output_id}.xlsx"
    if csv_path.is_file():
        return send_file(csv_path, as_attachment=True, download_name="cleaned_dataset.csv", mimetype="text/csv")
    if excel_path.is_file():
        return send_file(excel_path, as_attachment=True, download_name="cleaned_dataset.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    abort(404)


@app.get("/api/history")
def history():
    return jsonify({"history": get_history()})


@app.get("/api/report/<int:analysis_id>")
def report(analysis_id):
    record = get_analysis(analysis_id)
    if not record:
        abort(404)
    output_path = OUTPUT_DIR / f"quality_report_{analysis_id}.pdf"
    create_pdf_report(record, output_path)
    return send_file(output_path, as_attachment=True,
                     download_name=f"data_quality_report_{analysis_id}.pdf",
                     mimetype="application/pdf")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
