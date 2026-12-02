"""Keep-alive do PostgreSQL/Supabase para evitar pausa por inatividade (7 dias no Free Tier).

Uso local:
    python scripts/keepalive_db.py

Uso em CI (GitHub Actions):
    DATABASE_URL="postgresql+psycopg://..." python scripts/keepalive_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config.settings import load_settings


def ping_database() -> None:
    """Executa consulta leve nas tabelas reais do ERP para registrar atividade no Supabase."""
    settings = load_settings()
    if not settings.is_database_configured:
        raise RuntimeError(
            "Secret DATABASE_URL não configurado. "
            "No GitHub, cadastre em Settings -> Secrets and variables -> Actions -> New repository secret "
            "com o nome DATABASE_URL."
        )

    connect_args: dict[str, object] = {}
    if settings.database_url.startswith("postgresql+psycopg://"):
        connect_args["prepare_threshold"] = None

    engine = create_engine(
        settings.database_url,
        poolclass=NullPool,
        connect_args=connect_args,
        future=True,
    )
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT
                        current_database() AS database_name,
                        NOW() AS server_time,
                        (SELECT COUNT(*) FROM usuarios) AS total_usuarios,
                        (SELECT COUNT(*) FROM vendas) AS total_vendas,
                        (SELECT COUNT(*) FROM insumos) AS total_insumos
                    """
                )
            ).mappings().first()
    finally:
        engine.dispose()

    if not row:
        raise RuntimeError("A consulta de keep-alive não retornou resultados.")

    print(
        "[OK] Keep-alive Supabase executado com sucesso!\n"
        f"  • Banco    : {row['database_name']}\n"
        f"  • Hora UTC : {row['server_time']}\n"
        f"  • Registros: {row['total_usuarios']} usuários | {row['total_vendas']} vendas | {row['total_insumos']} insumos"
    )


if __name__ == "__main__":
    ping_database()
