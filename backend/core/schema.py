"""Compares the live tables with the ones the first migrations describe.

The migrations' SQL runs in a temporary schema, PostgreSQL describes both, and everything is rolled
back, so nothing changes and no table is locked.
"""
from importlib import import_module
from pathlib import Path

from django.db import connection, transaction

APPS = ["accounts", "problems", "races", "progression"]  # in order of their foreign keys
SCRATCH = "schema_check"

DESCRIBE = {
    "column": """
        select c.relname, c.relname || '.' || a.attname,
               format_type(a.atttypid, a.atttypmod) || case when a.attnotnull then ' not null' else '' end || coalesce(' default ' || pg_get_expr(d.adbin, d.adrelid), '')
        from pg_attribute a join pg_class c on c.oid = a.attrelid left join pg_attrdef d on d.adrelid = c.oid and d.adnum = a.attnum
        where c.relnamespace = %s::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped""",
    "constraint": """
        select c.relname, c.relname || '.' || k.conname, pg_get_constraintdef(k.oid)
        from pg_constraint k join pg_class c on c.oid = k.conrelid where k.connamespace = %s::regnamespace""",
    "index": """
        select c.relname, i.relname, pg_get_indexdef(i.oid)
        from pg_index x join pg_class i on i.oid = x.indexrelid join pg_class c on c.oid = x.indrelid where i.relnamespace = %s::regnamespace""",
    "enum": """
        select t.typname, t.typname, string_agg(e.enumlabel, ', ' order by e.enumsortorder)
        from pg_type t join pg_enum e on e.enumtypid = t.oid where t.typnamespace = %s::regnamespace group by t.typname""",
}


def initial_sql() -> str:
    return "\n".join((Path(import_module(f"{app}.migrations").__path__[0]) / "0001_schema.sql").read_text() for app in APPS)


def _describe(cursor, schema: str) -> dict[tuple[str, str], tuple[str, str]]:
    """{(kind, name): (owner, definition)}, where the owner is the table or the enum."""
    found = {}
    for kind, sql in DESCRIBE.items():
        cursor.execute(sql, [schema])
        for owner, name, definition in cursor.fetchall():
            found[kind, name] = (owner, definition.replace(f"{schema}.", ""))
    return found


def differences() -> list[str]:
    """One line per difference; empty when the database is as the first migrations describe it.
    Tables of other applications are ignored."""
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(f"create schema {SCRATCH}")
        cursor.execute(f"set local search_path = {SCRATCH}")
        cursor.execute(initial_sql().replace('"public".', f'"{SCRATCH}".'))
        expected = _describe(cursor, SCRATCH)
        cursor.execute("set local search_path = public")
        actual = _describe(cursor, "public")
        transaction.set_rollback(True)
    ours = {owner for owner, _ in expected.values()}
    lines = []
    for key in sorted(expected.keys() | {k for k, (owner, _) in actual.items() if owner in ours}):
        want, have = (side.get(key, ("", "missing"))[1] for side in (expected, actual))
        if want != have:
            lines.append(f"{key[0]} {key[1]}: expected {want}, found {have}")
    return lines
