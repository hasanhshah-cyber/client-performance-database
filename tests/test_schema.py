"""
test_schema.py

Validates the database schema: correct tables, correct columns, foreign
key relationships, and constraint enforcement (CHECK constraints on
status/platform/converted, and referential integrity).
"""

import os
import sqlite3

import pytest

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "client_performance.db")


@pytest.fixture
def conn():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()


def get_table_names(conn):
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in cur.fetchall()}


def get_column_names(conn, table):
    cur = conn.execute(f"PRAGMA table_info({table})")
    return [row[1] for row in cur.fetchall()]


def test_all_expected_tables_exist(conn):
    tables = get_table_names(conn)
    expected = {"clients", "campaigns", "leads", "appointments"}
    assert expected.issubset(tables)


def test_clients_columns(conn):
    cols = get_column_names(conn, "clients")
    assert cols == ["id", "name", "industry", "start_date", "status"]


def test_campaigns_columns(conn):
    cols = get_column_names(conn, "campaigns")
    assert cols == ["id", "client_id", "platform", "start_date", "budget"]


def test_leads_columns(conn):
    cols = get_column_names(conn, "leads")
    assert cols == ["id", "campaign_id", "date", "cost", "converted"]


def test_appointments_columns(conn):
    cols = get_column_names(conn, "appointments")
    assert cols == ["id", "lead_id", "date", "status"]


def test_clients_have_rows(conn):
    count = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
    assert count >= 8, "Expected at least 8 seeded clients"


def test_leads_have_at_least_200_rows(conn):
    count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    assert count >= 200, "Expected at least 200 seeded lead records"


def test_every_campaign_belongs_to_a_valid_client(conn):
    orphans = conn.execute(
        """
        SELECT COUNT(*) FROM campaigns camp
        LEFT JOIN clients c ON c.id = camp.client_id
        WHERE c.id IS NULL
        """
    ).fetchone()[0]
    assert orphans == 0


def test_every_lead_belongs_to_a_valid_campaign(conn):
    orphans = conn.execute(
        """
        SELECT COUNT(*) FROM leads l
        LEFT JOIN campaigns camp ON camp.id = l.campaign_id
        WHERE camp.id IS NULL
        """
    ).fetchone()[0]
    assert orphans == 0


def test_every_appointment_belongs_to_a_valid_lead(conn):
    orphans = conn.execute(
        """
        SELECT COUNT(*) FROM appointments a
        LEFT JOIN leads l ON l.id = a.lead_id
        WHERE l.id IS NULL
        """
    ).fetchone()[0]
    assert orphans == 0


def test_client_status_values_are_constrained(conn):
    cur = conn.execute("SELECT DISTINCT status FROM clients")
    statuses = {row[0] for row in cur.fetchall()}
    assert statuses.issubset({"active", "paused", "churned"})


def test_campaign_platform_values_are_constrained(conn):
    cur = conn.execute("SELECT DISTINCT platform FROM campaigns")
    platforms = {row[0] for row in cur.fetchall()}
    assert platforms.issubset({"Meta", "Google", "TikTok"})


def test_lead_converted_is_boolean_flag(conn):
    cur = conn.execute("SELECT DISTINCT converted FROM leads")
    values = {row[0] for row in cur.fetchall()}
    assert values.issubset({0, 1})


def test_appointment_status_values_are_constrained(conn):
    cur = conn.execute("SELECT DISTINCT status FROM appointments")
    statuses = {row[0] for row in cur.fetchall()}
    assert statuses.issubset({"scheduled", "completed", "no_show", "cancelled"})


def test_only_converted_leads_have_appointments(conn):
    bad = conn.execute(
        """
        SELECT COUNT(*) FROM appointments a
        JOIN leads l ON l.id = a.lead_id
        WHERE l.converted = 0
        """
    ).fetchone()[0]
    assert bad == 0, "Found appointments attached to non-converted leads"


def test_lead_cost_is_non_negative(conn):
    negative = conn.execute("SELECT COUNT(*) FROM leads WHERE cost < 0").fetchone()[0]
    assert negative == 0


def test_check_constraint_rejects_invalid_status(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO clients (name, industry, start_date, status) VALUES (?, ?, ?, ?)",
            ("Test Co", "Testing", "2026-01-01", "not_a_real_status"),
        )


def test_foreign_key_enforcement_rejects_orphan_campaign(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO campaigns (client_id, platform, start_date, budget) VALUES (?, ?, ?, ?)",
            (999999, "Meta", "2026-01-01", 500.0),
        )
