from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, validator


class TransactionBase(BaseModel):
    data: date
    descricao: str
    categoria: str | None = None
    tipo: str
    valor: float

    @validator("tipo")
    def validate_tipo(cls, value: str) -> str:
        if value not in {"receita", "despesa"}:
            raise ValueError("tipo deve ser 'receita' ou 'despesa'")
        return value


class TransactionCreate(TransactionBase):
    pass


class TransactionResponse(TransactionBase):
    id: int

    class Config:
        orm_mode = True


class UploadResponse(BaseModel):
    inseridos: int
    ignorados: int


class ChatRequest(BaseModel):
    mensagem: str


class ChatResponse(BaseModel):
    resposta: str
    valor: float
    categoria: str
    grafico: str
    sugestao: str
    detalhes: Optional[dict] = None


class ReportResponse(BaseModel):
    resposta: str
    valor: float
    categoria: str
    grafico: str
    sugestao: str
    detalhes: dict
