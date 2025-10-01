from __future__ import annotations

import base64
import json
import os
from datetime import date
from typing import Dict

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
CATEGORIES = [
    "",
    "alimentacao",
    "transporte",
    "lazer",
    "moradia",
    "saude",
    "investimentos",
    "outros",
]

st.set_page_config(page_title="Assistente Financeiro", layout="wide")

st.title("Assistente Financeiro Pessoal")


def decode_graphs(data: str | Dict[str, str]) -> Dict[str, str]:
    if isinstance(data, dict):
        return data
    if not data:
        return {}
    try:
        return json.loads(data)
    except json.JSONDecodeError:
        return {"grafico": data}


def show_graphs(graphs: Dict[str, str]):
    if not graphs:
        st.info("Nenhum grafico disponivel para os filtros informados.")
        return
    cols = st.columns(len(graphs))
    for (name, img_b64), col in zip(graphs.items(), cols):
        with col:
            st.markdown(f"**{name.title()}**")
            try:
                image_bytes = base64.b64decode(img_b64)
                st.image(image_bytes)
            except Exception:
                st.write(img_b64)


def list_transactions():
    try:
        response = requests.get(f"{API_URL}/transactions", timeout=30)
        response.raise_for_status()
        data = response.json()
        if data:
            df = pd.DataFrame(data)
            df["data"] = pd.to_datetime(df["data"]).dt.date
            st.dataframe(df)
        else:
            st.info("Nenhuma transacao cadastrada ainda.")
    except requests.RequestException as exc:
        st.error(f"Erro ao carregar transacoes: {exc}")


upload_tab, manual_tab, report_tab, chat_tab = st.tabs(
    ["Upload de Extrato", "Cadastro Manual", "Relatorios", "Assistente Conversacional"]
)

with upload_tab:
    st.header("Upload de Extratos")
    extrato = st.file_uploader("Selecione um arquivo (CSV, XLSX ou PDF)", type=["csv", "xlsx", "xls", "pdf"])
    if extrato and st.button("Enviar extrato"):
        files = {"file": (extrato.name, extrato.getvalue(), extrato.type or "application/octet-stream")}
        try:
            response = requests.post(f"{API_URL}/upload", files=files, timeout=60)
            response.raise_for_status()
            payload = response.json()
            st.success(
                f"Upload concluido: {payload['inseridos']} lancamentos inseridos, {payload['ignorados']} ignorados."
            )
        except requests.RequestException as exc:
            st.error(f"Falha no upload: {exc}")

    st.subheader("Transacoes recentes")
    list_transactions()

with manual_tab:
    st.header("Cadastro Manual")
    with st.form("manual_form"):
        data_input = st.date_input("Data", value=date.today())
        descricao = st.text_input("Descricao")
        categoria = st.selectbox("Categoria", CATEGORIES)
        tipo = st.selectbox("Tipo", ["despesa", "receita"])
        valor = st.number_input("Valor (R$)", min_value=-100000.0, max_value=1000000.0, step=10.0)
        submitted = st.form_submit_button("Cadastrar")
    if submitted:
        payload = {
            "data": data_input.isoformat(),
            "descricao": descricao,
            "categoria": categoria or None,
            "tipo": tipo,
            "valor": valor,
        }
        try:
            response = requests.post(f"{API_URL}/add", json=payload, timeout=30)
            response.raise_for_status()
            st.success("Transacao cadastrada com sucesso!")
        except requests.RequestException as exc:
            st.error(f"Erro ao cadastrar transacao: {exc}")

with report_tab:
    st.header("Relatorios e BI")
    with st.form("report_form"):
        col1, col2 = st.columns(2)
        with col1:
            use_start = st.checkbox("Filtrar data inicial", value=False)
            start_date = (
                st.date_input("Data inicial", value=date.today(), key="start_date")
                if use_start
                else None
            )
        with col2:
            use_end = st.checkbox("Filtrar data final", value=False)
            end_date = (
                st.date_input("Data final", value=date.today(), key="end_date")
                if use_end
                else None
            )
        submit_report = st.form_submit_button("Gerar relatorio")

        if submit_report:
            params = {}
            if start_date:
                params["start_date"] = start_date.isoformat()
            if end_date:
                params["end_date"] = end_date.isoformat()
            try:
                response = requests.get(f"{API_URL}/report", params=params, timeout=60)
                response.raise_for_status()
                payload = response.json()
                st.success(payload.get("resposta", "Relatorio gerado."))
                st.info(payload.get("sugestao", ""))
                detalhes = payload.get("detalhes", {})
                graphs = decode_graphs(payload.get("grafico", {}))
                show_graphs(graphs)
                if detalhes:
                    st.subheader("Totais")
                    st.json(detalhes)
            except requests.RequestException as exc:
                st.error(f"Falha ao gerar relatorio: {exc}")

with chat_tab:
    st.header("Converse com seu assistente")
    mensagem = st.text_area("Pergunte em linguagem natural", placeholder="Quanto gastei em alimentacao no ultimo mes?")
    if st.button("Enviar pergunta"):
        if not mensagem:
            st.warning("Digite uma pergunta para continuar.")
        else:
            try:
                response = requests.post(
                    f"{API_URL}/chat",
                    json={"mensagem": mensagem},
                    timeout=60,
                )
                response.raise_for_status()
                payload = response.json()
                st.success(payload.get("resposta", ""))
                st.info(payload.get("sugestao", ""))
                grafico = payload.get("grafico")
                if grafico:
                    try:
                        st.image(base64.b64decode(grafico))
                    except Exception:
                        st.write(grafico)
                detalhes = payload.get("detalhes")
                if detalhes:
                    st.json(detalhes)
            except requests.RequestException as exc:
                st.error(f"Falha ao consultar assistente: {exc}")
