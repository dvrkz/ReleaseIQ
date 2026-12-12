"""T011: validation rules for uploaded tables (src/data_validator.py)."""
import pandas as pd

from src.data_validator import validate_defect_report, validate_release_info, validate_test_report
from src.release_analyzer import analyze_release


def test_valid_test_report_has_no_errors_or_warnings(valid_test_df):
    report = validate_test_report(valid_test_df)

    assert report.ok
    assert report.warnings == []
    assert len(report.data) == 4


def test_valid_defect_report_has_no_errors_or_warnings(valid_defect_df):
    report = validate_defect_report(valid_defect_df)

    assert report.ok
    assert report.warnings == []
    assert len(report.data) == 3


def test_missing_status_column_is_named_and_found_columns_listed(valid_test_df):
    df = valid_test_df.drop(columns="Status")

    report = validate_test_report(df)

    assert not report.ok
    assert "Status" in report.errors[0]
    assert "Columns found in the file" in report.errors[0]
    assert "Test_Case_ID" in report.errors[0]


def test_header_alias_maps_to_canonical_column(valid_test_df):
    df = valid_test_df.rename(columns={"Test_Case_ID": "test case id"})

    report = validate_test_report(df)

    assert report.ok
    assert "Test_Case_ID" in report.data.columns
    assert len(report.data) == 4


def test_blank_id_row_is_skipped_with_spreadsheet_row_number(valid_test_df):
    blank = valid_test_df.iloc[[0]].assign(Test_Case_ID="")
    df = pd.concat([valid_test_df, blank], ignore_index=True)

    report = validate_test_report(df)

    assert report.ok
    assert len(report.data) == 4
    # Index 4 is the 5th data row, which is spreadsheet row 6 (header is row 1).
    assert any("blank Test_Case_ID" in w and "6" in w for w in report.warnings)


def test_duplicate_id_keeps_first_occurrence_and_warns(valid_test_df):
    duplicate = valid_test_df.iloc[[0]].assign(Status="Failed")
    df = pd.concat([valid_test_df, duplicate], ignore_index=True)

    report = validate_test_report(df)

    assert report.ok
    assert len(report.data) == 4
    tc1 = report.data[report.data["Test_Case_ID"] == "TC-001"].iloc[0]
    assert tc1["Status"] == "Passed"  # first occurrence kept
    assert any("duplicate" in w and "TC-001" in w for w in report.warnings)


def test_test_status_aliases_and_unknown_values(valid_test_df):
    df = valid_test_df.copy()
    df["Status"] = ["Pass", "Done", "Failed", "Blocked"]

    report = validate_test_report(df)

    assert report.ok
    assert list(report.data["Status"]) == ["Passed", "Unknown", "Failed", "Blocked"]
    assert any("Done" in w for w in report.warnings)
    # Unknown counts toward total tests but never as passed.
    assert (report.data["Status"] == "Passed").sum() == 1
    assert len(report.data) == 4


def test_defect_status_mapping(valid_defect_df):
    df = valid_defect_df.copy()
    df["Status"] = ["Fixed", "In Progress", "Done"]

    report = validate_defect_report(df)

    assert report.ok
    assert list(report.data["Status"]) == ["Closed", "Open", "Closed"]


def test_unrecognised_defect_status_is_labelled_unknown_and_counted_open(valid_test_df, valid_defect_df):
    df = valid_defect_df.copy()
    df["Status"] = ["Maybe", "Closed", "Closed"]

    report = validate_defect_report(df)

    assert report.ok
    assert report.data.loc[0, "Status"] == "Unknown"  # preserved, not silently converted
    assert any("counted as open" in w and "Maybe" in w for w in report.warnings)
    metrics = analyze_release(validate_test_report(valid_test_df).data, report.data)
    assert metrics.open_defects == 1
    assert metrics.closed_defects == 2


def test_unrecognised_severity_is_unknown_not_critical(valid_defect_df):
    df = valid_defect_df.copy()
    df["Severity"] = ["Blocker", "High", "Medium"]

    report = validate_defect_report(df)

    assert report.ok
    assert report.data.loc[0, "Severity"] == "Unknown"
    assert any("Severity" in w for w in report.warnings)


def test_blank_module_is_grouped_as_unspecified(valid_test_df):
    df = valid_test_df.copy()
    df.loc[0, "Module"] = ""

    report = validate_test_report(df)

    assert report.data.loc[0, "Module"] == "Unspecified"
    assert any("Unspecified" in w for w in report.warnings)


def test_release_info_valid_values_are_cleaned():
    values, errors = validate_release_info("  Sample Banking ", "2.0.0", "2027-01-15")

    assert errors == []
    assert values["project_name"] == "Sample Banking"
    assert values["planned_date"] == "2027-01-15"


def test_release_info_invalid_date_is_rejected():
    _, errors = validate_release_info("Sample Banking", "2.0.0", "2027-13-01")

    assert any("YYYY-MM-DD" in e for e in errors)


def test_release_info_blank_project_name_is_rejected():
    _, errors = validate_release_info("   ", "2.0.0", "2027-01-15")

    assert any("Project name is required" in e for e in errors)
