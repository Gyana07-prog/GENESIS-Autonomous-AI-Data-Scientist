"""Data loaders for CSV, Excel, JSON, Parquet, and restricted read-only SQL."""

import re
from pathlib import Path
from typing import Tuple

import pandas as pd
from sqlalchemy import create_engine, text

from app.core.exceptions import GenesisError

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json", ".parquet"}
_FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|truncate|exec|execute)\b",
    re.IGNORECASE,
)


def load_dataframe(file_path: Path, file_format: str | None = None) -> pd.DataFrame:
    """Load a dataset file into a Pandas DataFrame with encoding fallback."""
    ext = (file_format or file_path.suffix).lower()
    if not ext.startswith("."):
        ext = f".{ext}"

    if ext not in ALLOWED_EXTENSIONS:
        raise GenesisError(f"Unsupported file format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}")

    if ext == ".csv":
        for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                return pd.read_csv(file_path, encoding=enc)
            except UnicodeDecodeError:
                continue
        raise GenesisError("Unable to decode CSV file with supported encodings.")
    if ext in (".xlsx", ".xls"):
        return pd.read_excel(file_path)
    if ext == ".json":
        try:
            return pd.read_json(file_path)
        except ValueError:
            return pd.read_json(file_path, lines=True)
    if ext == ".parquet":
        return pd.read_parquet(file_path)

    raise GenesisError(f"Unhandled format: {ext}")


def save_versioned_parquet(df: pd.DataFrame, target_path: Path) -> Tuple[int, int]:
    """Save DataFrame as Parquet for fast, typed versioned storage."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(target_path, index=False)
    return int(df.shape[0]), int(df.shape[1])


def load_from_readonly_sql(connection_url: str, query: str, max_rows: int = 50000) -> pd.DataFrame:
    """Execute a strictly read-only SELECT query against a SQL database."""
    cleaned = query.strip().rstrip(";")
    if ";" in cleaned:
        raise GenesisError("Multi-statement SQL queries are not permitted.")
    if not cleaned.lower().startswith("select "):
        raise GenesisError("Only SELECT queries are permitted for read-only SQL ingestion.")
    if _FORBIDDEN_SQL.search(cleaned):
        raise GenesisError("Query contains forbidden SQL keywords.")

    if connection_url.startswith("sqlite:///"):
        db_path = connection_url.replace("sqlite:///", "", 1)
        uri = f"file:{db_path}?mode=ro"
        engine = create_engine(f"sqlite:///{uri}", connect_args={"uri": True})
    else:
        engine = create_engine(connection_url)

    with engine.connect() as conn:
        df = pd.read_sql_query(text(cleaned), conn)
    if len(df) > max_rows:
        df = df.head(max_rows)
    return df
