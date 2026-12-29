"""Proves that a run did not touch the shop's real database: reads it before and after."""

import hashlib

import psycopg
from django.conf import settings
from psycopg import sql


def connect(database, **options):
    config = settings.DATABASES["default"]
    return psycopg.connect(
        dbname=database, user=config["USER"], password=config["PASSWORD"],
        host=config["HOST"], port=config["PORT"], connect_timeout=5, **options,
    )  # fmt: skip


def real_database_state():
    """Row count and content hash of every table. Read-only; None if there is no real one."""
    try:
        connection = connect(settings.REAL_DATABASE)
    except psycopg.OperationalError:
        return None
    with connection:
        connection.read_only = True
        tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        ).fetchall()
        digest, rows = hashlib.sha256(), 0
        for (table,) in tables:
            # Visiting the site updates sessions; they are not shop data.
            if table == "django_session":
                continue
            query = "SELECT count(*), coalesce(md5(string_agg(md5(t::text), '' ORDER BY t::text)), '') FROM {} t"
            count, content = connection.execute(
                sql.SQL(query).format(sql.Identifier(table))
            ).fetchone()
            rows += count
            digest.update(f"{table}:{count}:{content}".encode())
    return {"tables": len(tables), "rows": rows, "hash": digest.hexdigest()[:16]}
