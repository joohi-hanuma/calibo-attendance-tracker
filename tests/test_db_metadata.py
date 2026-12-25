"""Offline structural parity test: database/schema.sql vs SQLAlchemy ORM metadata (no MySQL required)."""
import pathlib
import re
from app import create_app
from app.extensions import db

SCHEMA_SQL = pathlib.Path(__file__).resolve().parents[1] / 'database' / 'schema.sql'


def test_schema_sql_and_orm_have_identical_tables_columns_and_indexes():
    sql = SCHEMA_SQL.read_text(encoding='utf-8')
    blocks = re.findall(r'CREATE TABLE IF NOT EXISTS `(\w+)`\s*\((.*?)\)\s*ENGINE=', sql, re.S)
    sql_cols = {}
    sql_idxs = set()
    for tname, body in blocks:
        sql_cols[tname] = set(re.findall(r'^\s*`(\w+)`\s+', body, re.M))
        for idx_name in re.findall(r'^\s*INDEX\s+`(\w+)`\s*\(', body, re.M):
            sql_idxs.add((tname, idx_name))

    app = create_app({'TESTING': True})
    with app.app_context():
        orm_cols = {t: {c.name for c in tbl.columns} for t, tbl in db.metadata.tables.items()}
        orm_idxs = {
            (t, ix.name)
            for t, tbl in db.metadata.tables.items()
            for ix in tbl.indexes
        }

    assert set(sql_cols.keys()) == set(orm_cols.keys())
    assert len(sql_cols) == 14
    for tname in sql_cols:
        assert sql_cols[tname] == orm_cols[tname], f'Column mismatch on {tname}'

    # Every secondary index declared in schema.sql must also exist in SQLAlchemy models
    missing_in_orm = sql_idxs - orm_idxs
    assert not missing_in_orm, f'Missing indexes in ORM models: {sorted(missing_in_orm)}'
    assert len(orm_idxs) >= 21


def test_all_foreign_keys_declare_ondelete_and_onupdate():
    app = create_app({'TESTING': True})
    with app.app_context():
        for tname, tbl in db.metadata.tables.items():
            for fk in tbl.foreign_keys:
                assert fk.ondelete is not None, f'FK {tname}.{fk.parent.name} missing ondelete'
                assert fk.onupdate is not None, f'FK {tname}.{fk.parent.name} missing onupdate'


def test_init_script_sql_splitter_reads_all_tables():
    from scripts.init_db import _split_sql_statements
    stmts = _split_sql_statements(SCHEMA_SQL.read_text(encoding='utf-8'))
    create_table_count = sum(1 for s in stmts if s.upper().startswith('CREATE TABLE'))
    assert create_table_count == 14
