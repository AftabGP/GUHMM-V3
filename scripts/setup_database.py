"""Sprint 41 — Database setup script.

Creates guhmm_v2 database, installs TimescaleDB extension,
runs all schema scripts. Reads password from PGPASSWORD env var
or prompts interactively.

Usage:
    export PGPASSWORD='your_password'
    python scripts/setup_database.py
"""

import os
import sys
import getpass
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from pathlib import Path


def get_password() -> str:
    """Get PostgreSQL password from env or interactive prompt."""
    pw = os.environ.get("PGPASSWORD")
    if pw:
        return pw
    return getpass.getpass("PostgreSQL postgres password: ")


def get_connection(dbname: str = "postgres"):
    """Connect to PostgreSQL."""
    pw = get_password()
    return psycopg2.connect(
        host="localhost",
        port=5432,
        user="postgres",
        password=pw,
        dbname=dbname,
    )


def create_database():
    """Create guhmm_v2 database if it doesn't exist."""
    conn = get_connection("postgres")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pg_database WHERE datname = 'guhmm_v2'")
    if cur.fetchone():
        print("[OK] Database guhmm_v2 already exists")
    else:
        cur.execute("CREATE DATABASE guhmm_v2")
        print("[OK] Database guhmm_v2 created")

    cur.close()
    conn.close()


def install_timescaledb():
    """Try to install TimescaleDB extension."""
    conn = get_connection("guhmm_v2")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    try:
        cur.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
        print("[OK] TimescaleDB extension installed")
    except psycopg2.Error as e:
        print(f"[WARN] TimescaleDB not available: {e}")
        print("       Continuing without TimescaleDB (hypertables will be regular tables)")

    cur.close()
    conn.close()


def run_sql_file(filepath: str):
    """Execute a SQL file against guhmm_v2."""
    path = Path(filepath)
    if not path.exists():
        print(f"[SKIP] {filepath} not found")
        return

    sql = path.read_text(encoding="utf-8")
    conn = get_connection("guhmm_v2")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    try:
        cur.execute(sql)
        print(f"[OK] {filepath} executed successfully")
    except psycopg2.Error as e:
        print(f"[WARN] {filepath}: {e}")
        # Don't fail — some statements may already exist

    cur.close()
    conn.close()


def verify_tables():
    """Check that key tables exist."""
    conn = get_connection("guhmm_v2")
    cur = conn.cursor()

    cur.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name
    """)
    tables = [row[0] for row in cur.fetchall()]

    print(f"\n[INFO] Tables in guhmm_v2: {len(tables)}")
    for t in tables:
        print(f"       - {t}")

    expected = ["simulation_runs", "macro_series", "audit_log"]
    for t in expected:
        if t in tables:
            print(f"[OK] {t} exists")
        else:
            print(f"[MISS] {t} NOT found")

    cur.close()
    conn.close()


def main():
    project_root = Path(__file__).parent.parent

    print("=== GUHMM V2 Database Setup (Sprint 41) ===\n")

    # Step 1: Create database
    print("Step 1: Creating database...")
    create_database()

    # Step 2: TimescaleDB
    print("\nStep 2: Installing TimescaleDB...")
    install_timescaledb()

    # Step 3: Run schema scripts
    print("\nStep 3: Running schema scripts...")
    scripts = [
        project_root / "scripts" / "create_evidence_tables.sql",
        project_root / "scripts" / "create_macro_tables.sql",
        project_root / "scripts" / "create_audit_tables.sql",
    ]
    for script in scripts:
        run_sql_file(str(script))

    # Step 4: Verify
    print("\nStep 4: Verification...")
    verify_tables()

    # Print connection string for other tools
    print(f"\n[INFO] Set this env var for other GUHMM tools:")
    print(f"  export GUHMM_DB_URL=postgresql://postgres:$PGPASSWORD@localhost:5432/guhmm_v2")
    print("\nDone.")


if __name__ == "__main__":
    main()
