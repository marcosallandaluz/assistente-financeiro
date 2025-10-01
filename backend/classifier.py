from __future__ import annotations

import re
from typing import Dict

CATEGORIES = {
    "alimentacao": {"mercado", "restaurante", "supermercado", "ifood", "ubereats", "pizza"},
    "transporte": {"uber", "99", "combustivel", "metro", "onibus", "estacionamento"},
    "lazer": {"cinema", "netflix", "spotify", "lazer", "show", "teatro"},
    "moradia": {"aluguel", "condominio", "energia", "luz", "agua", "internet"},
    "saude": {"farmacia", "medico", "plano", "hospital", "dentista"},
    "investimentos": {"tesouro", "cdb", "acao", "investimento", "poupanca", "aporte"},
}

DEFAULT_CATEGORY = "outros"


def classify(description: str, value: float) -> str:
    description_norm = re.sub(r"[^a-z0-9]", " ", description.lower())
    for category, keywords in CATEGORIES.items():
        if any(keyword in description_norm for keyword in keywords):
            return category
    if value >= 0:
        return "investimentos" if "invest" in description_norm else DEFAULT_CATEGORY
    return DEFAULT_CATEGORY


def ensure_category(description: str, value: float, provided: str | None = None) -> str:
    if provided and provided.strip():
        return provided.lower()
    return classify(description, value)


def category_mapping() -> Dict[str, str]:
    mapping = {name: name for name in CATEGORIES}
    mapping.update({"outros": "outros"})
    return mapping
