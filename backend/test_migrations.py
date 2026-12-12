import os
import sys
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.config import normalize_database_url
from app.db.models import ComplianceRule, FontHeightThreshold
from app.db.seed import seed_database


def test_database_url_normalization():
    assert normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("sqlite:///./test.db") == "sqlite:///./test.db"


def test_alembic_upgrade_downgrade_and_idempotent_seed(tmp_path, monkeypatch):
    db_file = (tmp_path / "alembic_test.db").as_posix()
    url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", url)

    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))

    command.upgrade(cfg, "head")
    eng = create_engine(url)
    tables = set(inspect(eng).get_table_names())
    assert {"users", "inspections", "compliance_rules", "compliance_thresholds", "alembic_version"} <= tables

    # Seed twice directly against the Alembic-migrated DB and verify idempotency
    from sqlalchemy.orm import sessionmaker

    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    seed_database(LocalSession)
    seed_database(LocalSession)

    db = LocalSession()
    try:
        assert db.query(ComplianceRule).count() == 10
        assert db.query(FontHeightThreshold).count() == 5
    finally:
        db.close()

    command.downgrade(cfg, "base")
    tables_after = set(inspect(eng).get_table_names())
    assert "inspections" not in tables_after
    assert "users" not in tables_after
    command.upgrade(cfg, "head")
