from __future__ import annotations

import io
from datetime import datetime
from typing import Iterable, List

import pandas as pd
import pdfplumber

REQUIRED_COLUMNS = {"data", "descricao", "valor"}


def read_csv(file_bytes: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(file_bytes))


def read_xlsx(file_bytes: bytes) -> pd.DataFrame:
    return pd.read_excel(io.BytesIO(file_bytes))


def read_pdf(file_bytes: bytes) -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                df = pd.DataFrame(table[1:], columns=table[0])
                frames.append(df)
    if not frames:
        raise ValueError("Nenhuma tabela encontrada no PDF")
    df = pd.concat(frames, ignore_index=True)
    return df


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.rename(columns={col: col.lower().strip() for col in df.columns})
    if "tipo" not in normalized.columns:
        normalized["tipo"] = normalized["valor"].apply(lambda v: "receita" if float(v) >= 0 else "despesa")
    if "categoria" not in normalized.columns:
        normalized["categoria"] = ""
    missing = REQUIRED_COLUMNS - set(normalized.columns)
    if missing:
        raise ValueError(f"Colunas obrigatorias ausentes: {missing}")
    normalized["data"] = normalized["data"].apply(_parse_date)
    normalized["valor"] = normalized["valor"].astype(float)
    normalized["descricao"] = normalized["descricao"].astype(str)
    normalized["categoria"] = normalized["categoria"].fillna("")
    normalized["tipo"] = normalized["tipo"].str.lower()
    normalized.loc[~normalized["tipo"].isin(["receita", "despesa"]), "tipo"] = "despesa"
    return normalized[["data", "descricao", "valor", "categoria", "tipo"]]


def _parse_date(value: object) -> datetime.date:
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, "date"):
        return value.date()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Data invalida: {value}")


def read_file(filename: str, file_bytes: bytes) -> pd.DataFrame:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = read_csv(file_bytes)
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = read_xlsx(file_bytes)
    elif lower.endswith(".pdf"):
        df = read_pdf(file_bytes)
    else:
        raise ValueError("Formato nao suportado")
    return normalize_columns(df)


def dataframe_to_records(df: pd.DataFrame) -> Iterable[dict]:
    for _, row in df.iterrows():
        yield row.to_dict()
