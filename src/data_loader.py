"""Safe loading of CSV / Excel uploads into pandas DataFrames."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import MAX_ROWS, MAX_UPLOAD_MB

SUPPORTED_EXTENSIONS = (".csv", ".xlsx")


class DataLoadError(Exception):
    """Raised with a user-friendly message when a file cannot be loaded."""


def _resolve_path(file_obj) -> Path | None:
    if file_obj is None or file_obj == "":
        return None
    # Gradio may hand us a str path, a tempfile wrapper with .name, or a dict.
    # Check paths first: pathlib.Path also has a .name attribute (filename only).
    if isinstance(file_obj, (str, Path)):
        return Path(file_obj)
    if isinstance(file_obj, dict):
        file_obj = file_obj.get("path") or file_obj.get("name")
    path = getattr(file_obj, "name", file_obj)
    return Path(str(path))


def load_table(file_obj, label: str = "File") -> pd.DataFrame:
    """Load a .csv or .xlsx file as an all-text DataFrame.

    Everything is read as text (``dtype=str``) so that validation, not pandas
    type-guessing, decides what is valid. Raises :class:`DataLoadError`.
    """
    path = _resolve_path(file_obj)
    if path is None:
        raise DataLoadError(f"{label}: no file was provided.")
    if not path.exists() or not path.is_file():
        raise DataLoadError(f"{label}: the file could not be found. Please upload it again.")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        shown = ext or "(no extension)"
        raise DataLoadError(
            f"{label}: unsupported file format '{shown}'. Please upload a .csv or .xlsx file."
        )

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_UPLOAD_MB:
        raise DataLoadError(
            f"{label}: the file is {size_mb:.1f} MB, which exceeds the {MAX_UPLOAD_MB} MB limit."
        )
    if path.stat().st_size == 0:
        raise DataLoadError(f"{label}: the file is empty.")

    try:
        if ext == ".csv":
            try:
                df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            except UnicodeDecodeError:
                df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="latin-1")
        else:
            df = pd.read_excel(path, dtype=str, keep_default_na=False, engine="openpyxl")
    except pd.errors.EmptyDataError:
        raise DataLoadError(f"{label}: the file is empty.") from None
    except pd.errors.ParserError as exc:
        raise DataLoadError(f"{label}: the CSV is malformed ({_short(exc)}).") from None
    except Exception as exc:  # corrupt xlsx, password-protected, etc.
        raise DataLoadError(
            f"{label}: the file could not be read. It may be corrupt, password-protected or "
            f"not a real {ext} file ({_short(exc)})."
        ) from None

    df = df.fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    # Drop rows where every cell is blank.
    blank = df.apply(lambda col: col.astype(str).str.strip() == "").all(axis=1)
    df = df.loc[~blank].reset_index(drop=True)

    if len(df.columns) == 0 or df.empty:
        raise DataLoadError(f"{label}: the file has no data rows (only headers or blank lines).")
    if len(df) > MAX_ROWS:
        raise DataLoadError(f"{label}: {len(df):,} rows found; the limit is {MAX_ROWS:,} rows.")
    return df


def _short(exc: Exception) -> str:
    text = " ".join(str(exc).split())
    return text[:150] + ("…" if len(text) > 150 else "")
