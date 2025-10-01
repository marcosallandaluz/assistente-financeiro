from __future__ import annotations

from datetime import date
from typing import Generator

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import chatbot
from .classifier import ensure_category
from .database import Base, SessionLocal, engine
from .models import Transaction
from .parsers import dataframe_to_records, read_file
from .reporting import build_report
from .schemas import (
    ChatRequest,
    ChatResponse,
    ReportResponse,
    TransactionCreate,
    TransactionResponse,
    UploadResponse,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Assistente Financeiro")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.post("/add", response_model=TransactionResponse)
def add_transaction(transaction: TransactionCreate, db: Session = Depends(get_db)):
    categoria = ensure_category(transaction.descricao, transaction.valor, transaction.categoria)
    db_transaction = Transaction(
        data=transaction.data,
        descricao=transaction.descricao,
        categoria=categoria,
        tipo=transaction.tipo,
        valor=transaction.valor,
    )
    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)
    return TransactionResponse.from_orm(db_transaction)


@app.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        contents = await file.read()
        df = read_file(file.filename, contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    inseridos = 0
    ignorados = 0
    for record in dataframe_to_records(df):
        categoria = ensure_category(record["descricao"], record["valor"], record.get("categoria"))
        transaction = Transaction(
            data=record["data"],
            descricao=record["descricao"],
            categoria=categoria,
            tipo=record.get("tipo", "despesa"),
            valor=record["valor"],
        )
        try:
            db.add(transaction)
            db.commit()
            inseridos += 1
        except Exception:
            db.rollback()
            ignorados += 1
    return UploadResponse(inseridos=inseridos, ignorados=ignorados)


@app.get("/report", response_model=ReportResponse)
def get_report(start_date: str | None = None, end_date: str | None = None, db: Session = Depends(get_db)):
    start = _parse_optional_date(start_date)
    end = _parse_optional_date(end_date)
    resumo, detalhes = build_report(db, start, end)
    resumo["detalhes"] = detalhes
    return ReportResponse(**resumo)


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    resposta = chatbot.process_message(db, request.mensagem)
    return ChatResponse(**resposta)


@app.get("/transactions", response_model=list[TransactionResponse])
def list_transactions(db: Session = Depends(get_db)):
    records = db.query(Transaction).order_by(Transaction.data.desc()).all()
    return [TransactionResponse.from_orm(item) for item in records]


@app.get("/health")
def healthcheck():
    return {"status": "ok"}


def _parse_optional_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Data invalida: {value}") from exc
