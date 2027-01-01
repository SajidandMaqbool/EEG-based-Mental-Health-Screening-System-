"""US-28: database triggers that make audit_logs append-only, even for raw SQL."""
from sqlalchemy import text
from sqlalchemy.engine import Engine

SQLITE = [
    """CREATE TRIGGER IF NOT EXISTS audit_logs_no_update BEFORE UPDATE ON audit_logs
       BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only'); END""",
    """CREATE TRIGGER IF NOT EXISTS audit_logs_no_delete BEFORE DELETE ON audit_logs
       BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only'); END""",
]
POSTGRES = [
    """CREATE OR REPLACE FUNCTION audit_logs_block() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS audit_logs_append_only ON audit_logs",
    """CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs
       FOR EACH STATEMENT EXECUTE FUNCTION audit_logs_block()""",
]


def protect_audit_logs(engine: Engine) -> None:
    statements = {"sqlite": SQLITE, "postgresql": POSTGRES}.get(engine.dialect.name, [])
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
