"""T009: CSV / XLSX loading and file-level errors (src/data_loader.py)."""
import pytest

from src.data_loader import DataLoadError, load_table

TEST_COLUMNS = ["Test_Case_ID", "Test_Scenario", "Module", "Status", "Priority"]
TEST_HEADER = ",".join(TEST_COLUMNS) + "\n"


def test_csv_loads_all_cells_as_text(write_csv):
    path = write_csv(
        "tests.csv",
        TEST_HEADER + "TC-001,Login,Login,Passed,High\nTC-002,Logout,,Failed,\n",
    )

    df = load_table(path, "Test")

    assert list(df.columns) == TEST_COLUMNS
    assert len(df) == 2
    assert all(isinstance(v, str) for col in df.columns for v in df[col])
    # Blank cells are empty strings, not NaN.
    assert df.loc[1, "Module"] == ""
    assert df.loc[1, "Priority"] == ""


def test_xlsx_loads_via_write_xlsx(write_xlsx):
    path = write_xlsx(
        "tests.xlsx",
        [
            TEST_COLUMNS,
            ["TC-001", "Login", "Login", "Passed", "High"],
            ["TC-002", "Logout", "Login", "Failed", "Low"],
        ],
    )

    df = load_table(path, "Test")

    assert len(df) == 2
    assert df.loc[0, "Status"] == "Passed"
    assert df.loc[1, "Test_Case_ID"] == "TC-002"


def test_blank_rows_are_removed(write_csv):
    path = write_csv(
        "tests.csv",
        TEST_HEADER
        + "TC-001,Login,Login,Passed,High\n"
        + ",,,,\n"
        + "   ,  ,,,\n"
        + "TC-002,Logout,Login,Failed,Low\n",
    )

    df = load_table(path, "Test")

    assert len(df) == 2
    assert list(df["Test_Case_ID"]) == ["TC-001", "TC-002"]


def test_no_file_provided_is_rejected():
    with pytest.raises(DataLoadError, match="no file was provided"):
        load_table(None, "Test")


def test_missing_path_is_rejected(tmp_path):
    with pytest.raises(DataLoadError, match="could not be found"):
        load_table(tmp_path / "does_not_exist.csv", "Test")


def test_unsupported_extension_is_rejected(write_csv):
    path = write_csv("report.pdf", TEST_HEADER + "TC-001,Login,Login,Passed,High\n")

    with pytest.raises(DataLoadError, match=r"\.csv or \.xlsx"):
        load_table(path, "Test")


def test_zero_byte_file_is_rejected(write_csv):
    path = write_csv("empty.csv", "")

    with pytest.raises(DataLoadError, match="is empty"):
        load_table(path, "Test")


def test_header_only_file_is_rejected(write_csv):
    path = write_csv("header_only.csv", TEST_HEADER)

    with pytest.raises(DataLoadError, match="no data rows"):
        load_table(path, "Test")


def test_file_over_size_limit_is_rejected(tmp_path):
    path = tmp_path / "too_big.csv"
    path.write_bytes(b"x" * (11 * 1024 * 1024))

    with pytest.raises(DataLoadError, match="exceeds the 10 MB limit"):
        load_table(path, "Test")
