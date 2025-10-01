from __future__ import annotations

import base64
import json
import re
from datetime import date
from io import BytesIO
from typing import Dict, Tuple

import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy.orm import Session

from .classifier import category_mapping
from .models import Transaction

MONTHS = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "março": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}


def process_message(session: Session, message: str) -> Dict:
    normalized = message.lower()
    categoria = detect_category(normalized)
    start, end = detect_period(normalized)

    df = fetch_transactions(session, categoria, start, end)

    if df.empty:
        resposta = "Nao encontrei transacoes para os criterios informados."
        grafico = json.dumps({})
        return {
            "resposta": resposta,
            "valor": 0.0,
            "categoria": categoria or "",
            "grafico": grafico,
            "sugestao": "Considere registrar novas transacoes ou revisar os filtros utilizados.",
            "detalhes": {},
        }

    total = float(df["valor"].sum())
    resposta = build_answer(df, categoria, start, end, total)
    grafico = build_graph(df)
    sugestao, detalhes = build_suggestion(df)

    return {
        "resposta": resposta,
        "valor": round(total, 2),
        "categoria": categoria or infer_top_category(df),
        "grafico": grafico,
        "sugestao": sugestao,
        "detalhes": detalhes,
    }


def fetch_transactions(
    session: Session, categoria: str | None, start: date | None, end: date | None
) -> pd.DataFrame:
    query = session.query(Transaction)
    if categoria:
        query = query.filter(Transaction.categoria == categoria)
    if start:
        query = query.filter(Transaction.data >= start)
    if end:
        query = query.filter(Transaction.data <= end)
    df = pd.read_sql(query.statement, session.bind)
    if df.empty:
        return pd.DataFrame(columns=["data", "categoria", "tipo", "valor", "descricao"])
    df["data"] = pd.to_datetime(df["data"]).dt.date
    return df


def detect_category(message: str) -> str | None:
    mapping = category_mapping()
    for name in mapping:
        if name in message:
            return mapping[name]
    return None


def detect_period(message: str) -> Tuple[date | None, date | None]:
    today = date.today()
    month_match = None
    for month_name, month_num in MONTHS.items():
        if month_name in message:
            month_match = month_num
            break
    if month_match:
        year_match = re.search(r"(20\d{2})", message)
        year = int(year_match.group(1)) if year_match else today.year
        start = date(year, month_match, 1)
        if month_match == 12:
            end = date(year, 12, 31)
        else:
            end = date(year, month_match + 1, 1) - pd.Timedelta(days=1)
            end = end.date()
        return start, end

    if "ultimo mes" in message or "último mes" in message:
        first_day = (today.replace(day=1) - pd.DateOffset(months=1)).date()
        last_day = today.replace(day=1) - pd.DateOffset(days=1)
        return first_day, last_day.date()

    if "este mes" in message or "mes atual" in message:
        first_day = today.replace(day=1)
        return first_day, today

    return None, None


def build_answer(
    df: pd.DataFrame, categoria: str | None, start: date | None, end: date | None, total: float
) -> str:
    periodo = ""
    if start and end:
        periodo = f" entre {start.strftime('%d/%m/%Y')} e {end.strftime('%d/%m/%Y')}"
    categoria_txt = f" na categoria {categoria}" if categoria else ""
    return f"Foram registrados R$ {total:.2f}{categoria_txt}{periodo}."


def build_graph(df: pd.DataFrame) -> str:
    df_sorted = df.sort_values("data")
    acumulado = df_sorted.assign(acumulado=df_sorted["valor"].cumsum())
    fig, ax = plt.subplots()
    ax.plot(acumulado["data"], acumulado["acumulado"], marker="o")
    ax.set_title("Acumulado do Periodo")
    ax.set_xlabel("Data")
    ax.set_ylabel("Valor (R$)")
    fig.autofmt_xdate()
    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")


def build_suggestion(df: pd.DataFrame) -> Tuple[str, Dict]:
    media_diaria = float(df["valor"].mean()) if not df.empty else 0.0
    reducao = media_diaria * 0.15
    economia_mensal = reducao * 30
    economia_anual = economia_mensal * 12
    sugestao = (
        "Reduza gastos recorrentes em cerca de 15% focando nos maiores valores para economizar "
        f"aproximadamente R$ {economia_mensal:.2f} por mes e R$ {economia_anual:.2f} no ano. "
        "Considere investir essa economia em um fundo indexado ao CDI."
    )
    detalhes = {
        "media_diaria": round(media_diaria, 2),
        "economia_mensal": round(economia_mensal, 2),
        "economia_anual": round(economia_anual, 2),
    }
    return sugestao, detalhes


def infer_top_category(df: pd.DataFrame) -> str:
    if "categoria" not in df.columns or df.empty:
        return ""
    agrupado = df.groupby("categoria")["valor"].sum()
    if agrupado.empty:
        return ""
    return str(agrupado.idxmax())
