from __future__ import annotations

import base64
import json
from datetime import date
from io import BytesIO
from typing import Dict, Tuple

import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy.orm import Session

from .models import Transaction


def fetch_transactions(session: Session, start: date | None, end: date | None) -> pd.DataFrame:
    query = session.query(Transaction)
    if start:
        query = query.filter(Transaction.data >= start)
    if end:
        query = query.filter(Transaction.data <= end)
    df = pd.read_sql(query.statement, session.bind)
    if df.empty:
        return pd.DataFrame(columns=["data", "descricao", "categoria", "tipo", "valor"])
    df["data"] = pd.to_datetime(df["data"]).dt.date
    return df


def build_report(session: Session, start: date | None, end: date | None) -> Tuple[Dict, Dict]:
    df = fetch_transactions(session, start, end)
    if df.empty:
        return (
            {
                "resposta": "Nenhuma transacao encontrada para o periodo informado.",
                "valor": 0.0,
                "categoria": "",
                "grafico": json.dumps({}),
                "sugestao": "Cadastre novas transacoes para visualizar relatorios.",
            },
            {"total_por_categoria": {}, "serie_mensal": {}, "totais": {"receitas": 0.0, "despesas": 0.0}},
        )

    df["mes"] = pd.to_datetime(df["data"]).dt.to_period("M").astype(str)
    df_receitas = df[df["tipo"] == "receita"]
    df_despesas = df[df["tipo"] == "despesa"]

    total_receitas = float(df_receitas["valor"].sum()) if not df_receitas.empty else 0.0
    total_despesas = float(df_despesas["valor"].sum()) if not df_despesas.empty else 0.0

    total_por_categoria = df_despesas.groupby("categoria")["valor"].sum().sort_values(ascending=False)
    serie_mensal = df.groupby(["mes", "tipo"])["valor"].sum().unstack(fill_value=0)

    graficos = gerar_graficos(df, total_por_categoria, serie_mensal)
    resumo = gerar_resumo(total_receitas, total_despesas, total_por_categoria, graficos)

    detalhes = {
        "total_por_categoria": total_por_categoria.round(2).to_dict(),
        "serie_mensal": serie_mensal.round(2).to_dict(),
        "totais": {
            "receitas": round(total_receitas, 2),
            "despesas": round(total_despesas, 2),
            "saldo": round(total_receitas - total_despesas, 2),
        },
    }

    return resumo, detalhes


def gerar_resumo(
    total_receitas: float,
    total_despesas: float,
    total_por_categoria: pd.Series,
    graficos: Dict[str, str],
) -> Dict:
    if total_por_categoria.empty:
        categoria = ""
        maior_gasto = 0.0
    else:
        categoria = total_por_categoria.idxmax()
        maior_gasto = float(total_por_categoria.max())

    saldo = total_receitas - total_despesas
    resposta = (
        f"Total de receitas: R$ {total_receitas:.2f}. Total de despesas: R$ {total_despesas:.2f}. "
        f"Saldo do periodo: R$ {saldo:.2f}."
    )

    if categoria:
        resposta += f" Maior gasto em {categoria} com R$ {maior_gasto:.2f}."

    economia_recomendada = max(maior_gasto * 0.1, 0.0)
    projecao_anual = economia_recomendada * 12
    sugestao = (
        f"Reduza cerca de R$ {economia_recomendada:.2f} por mes na categoria {categoria} para economizar "
        f"R$ {projecao_anual:.2f} no ano e considere investir em um CDB com liquidez diaria."
        if categoria
        else "Mantenha o acompanhamento mensal para identificar oportunidades de economia."
    )

    return {
        "resposta": resposta,
        "valor": float(total_despesas),
        "categoria": categoria,
        "grafico": json.dumps(graficos),
        "sugestao": sugestao,
    }


def gerar_graficos(df: pd.DataFrame, total_por_categoria: pd.Series, serie_mensal: pd.DataFrame) -> Dict[str, str]:
    graficos = {}

    if not total_por_categoria.empty:
        fig_pie, ax_pie = plt.subplots()
        total_por_categoria.plot(kind="pie", ax=ax_pie, autopct="%1.1f%%")
        ax_pie.set_ylabel("")
        graficos["pizza"] = figura_para_base64(fig_pie)

    if not serie_mensal.empty:
        fig_bar, ax_bar = plt.subplots()
        serie_mensal.plot(kind="bar", ax=ax_bar)
        ax_bar.set_title("Receitas vs Despesas por Mes")
        ax_bar.set_xlabel("Mes")
        ax_bar.set_ylabel("Valor (R$)")
        graficos["barras"] = figura_para_base64(fig_bar)

    if not df.empty:
        df_sorted = df.sort_values("data")
        fig_line, ax_line = plt.subplots()
        for tipo, data_tipo in df_sorted.groupby("tipo"):
            ax_line.plot(data_tipo["data"], data_tipo["valor"].cumsum(), label=tipo.title())
        ax_line.legend()
        ax_line.set_title("Acumulado por Tipo")
        ax_line.set_xlabel("Data")
        ax_line.set_ylabel("Valor (R$)")
        graficos["linhas"] = figura_para_base64(fig_line)

    return graficos


def figura_para_base64(fig) -> str:
    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")
