import io
import pandas as pd
import pytest
import app as application
from analysis.data_quality import analyze_dataset
from cleaning.cleaner import clean_dataset


def test_analysis_reports_missing_duplicates_and_outliers():
    frame = pd.DataFrame({
        "name": ["Asha", "Ravi", "Asha", "Meera", "Dev"],
        "score": [10, 11, 10, None, 90]
    })
    result = analyze_dataset(frame)
    assert result["overview"]["rows"] == 5
    assert result["overview"]["missing_cells"] == 1
    assert result["overview"]["duplicate_rows"] == 1
    assert result["score"]["overall"] <= 100
    assert any(issue["type"] == "Potential outliers" for issue in result["issues"])


def test_cleaning_only_applies_selected_operations():
    frame = pd.DataFrame({"name": [" Asha ", "Ravi", "Ravi"], "marks": [10, None, None]})
    cleaned, summary = clean_dataset(frame, {"trim_whitespace": True, "remove_duplicates": True, "fill_missing": "median"})
    assert cleaned.iloc[0]["name"] == "Asha"
    assert len(cleaned) == 2
    assert cleaned["marks"].isna().sum() == 0
    assert frame.iloc[0]["name"] == " Asha "
    assert summary


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(application, "OUTPUT_DIR", tmp_path / "outputs")
    monkeypatch.setattr("database.db_manager.DB_PATH", tmp_path / "test.db")
    from database.db_manager import init_db
    init_db()
    application.UPLOAD_DIR.mkdir()
    application.OUTPUT_DIR.mkdir()
    application.app.config["TESTING"] = True
    application.app.config["sources"] = {}
    with application.app.test_client() as client:
        yield client


def test_upload_analysis_and_cleaning(client):
    content = b"name,age\nAsha,20\nRavi,21\nRavi,21\n"
    response = client.post("/api/analyze", data={"file": (io.BytesIO(content), "people.csv")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["overview"]["rows"] == 3
    analysis_id = payload["analysis_id"]
    clean_response = client.post(f"/api/clean/{analysis_id}", json={"operations": {"remove_duplicates": True}})
    assert clean_response.status_code == 200
    assert clean_response.get_json()["rows_after"] == 2


def test_rejects_unsupported_file(client):
    response = client.post("/api/analyze", data={"file": (io.BytesIO(b"hello"), "notes.txt")},
                           content_type="multipart/form-data")
    assert response.status_code == 400


def test_quality_score_penalises_real_data_problems():
    frame = pd.DataFrame({
        "Student_ID": [1, 2, 3, 4, 5, 6],
        "Age": [19, "twenty", 200, 20, 21, 22],
        "Annual_Fee_INR": [80000, 85000, -500, 82000, 81000, 83000],
        "Enrollment_Date": ["2025-01-01", "not-a-date", "2025-01-03", "2025-01-04", "2025-01-05", "2025-01-06"],
        "Status": ["Active", "active", "ACTIVE", "Inactive", "Active", "Active"],
    })
    result = analyze_dataset(frame)
    assert result["score"]["dimensions"]["validity"] < 100
    assert result["score"]["dimensions"]["consistency"] < 100
    assert result["score"]["overall"] < 95
    issue_types = {issue["type"] for issue in result["issues"]}
    assert {"Invalid numeric values", "Out-of-range values", "Negative amount", "Invalid date values"} <= issue_types


def test_valid_dataset_receives_full_score():
    frame = pd.DataFrame({"Student_ID": [1, 2, 3], "Age": [19, 20, 21],
                          "Annual_Fee_INR": [80000, 85000, 82000],
                          "Enrollment_Date": ["2025-01-01", "2025-01-02", "2025-01-03"],
                          "Status": ["Active", "Inactive", "Active"]})
    result = analyze_dataset(frame)
    assert result["score"]["overall"] == 100


def test_excel_upload_creates_cleaned_excel_download(client):
    buffer = io.BytesIO()
    pd.DataFrame({"name": [" Asha ", "Ravi"], "age": [20, 21]}).to_excel(buffer, index=False)
    buffer.seek(0)
    response = client.post("/api/analyze", data={"file": (buffer, "people.xlsx")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    analysis_id = response.get_json()["analysis_id"]
    clean_response = client.post(f"/api/clean/{analysis_id}",
                                 json={"operations": {"trim_whitespace": True}})
    assert clean_response.status_code == 200
    payload = clean_response.get_json()
    assert payload["download_name"].endswith(".xlsx")
    download_response = client.get(payload["download_url"])
    assert download_response.status_code == 200
    cleaned = pd.read_excel(io.BytesIO(download_response.data))
    assert cleaned.loc[0, "name"] == "Asha"
