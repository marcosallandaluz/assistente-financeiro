from __future__ import annotations

from datetime import date

from sqlalchemy import Column, Date, Float, Integer, String

from .database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    data = Column(Date, nullable=False, index=True)
    descricao = Column(String(255), nullable=False)
    categoria = Column(String(50), nullable=False)
    tipo = Column(String(20), nullable=False)  # receita ou despesa
    valor = Column(Float, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "data": self.data.isoformat() if isinstance(self.data, date) else self.data,
            "descricao": self.descricao,
            "categoria": self.categoria,
            "tipo": self.tipo,
            "valor": self.valor,
        }
