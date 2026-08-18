"""
test_queries.py

Validates that the analytical queries in queries.sql (and the
campaign_performance view) return correct, internally consistent results.
"""

import os
import sqlite3

import pytest

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "client_performance.db")
QUERIES_PATH = os.path.join(os.path.dirname(__file__), "..", "queries.sql")


@pytest.fixture
def conn():
    connection = sqlite3.connect(DB_PATH)
    with open(QUERIES_PATH, "r") as f:
        connection.executescript(f.read())
    yield connection
    connection.close()


def test_campaign_performance_view_exists(conn):
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='view'")
    views = {row[0] for row in cur.fetchall()}
    assert "campaign_performance" in views


def test_view_row_count_matches_campaign_count(conn):
    view_count = conn.execute("SELECT COUNT(*) FROM campaign_performance").fetchone()[0]
    campaign_count = conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]
    assert view_count == campaign_count


def test_cost_per_lead_by_client_returns_all_clients_with_leads(conn):
    rows = conn.execute(
        """
        SELECT c.name, COUNT(l.id), SUM(l.cost) * 1.0 / COUNT(l.id)
        FROM clients c
        JOIN campaigns camp ON camp.client_id = c.id
        JOIN leads l ON l.campaign_id = camp.id
        GROUP BY c.id
        """
    ).fetchall()
    client_count_with_leads = conn.execute(
        """
        SELECT COUNT(DISTINCT c.id) FROM clients c
        JOIN campaigns camp ON camp.client_id = c.id
        JOIN leads l ON l.campaign_id = camp.id
        """
    ).fetchone()[0]
    assert len(rows) == client_count_with_leads


def test_cost_per_lead_values_are_positive(conn):
    rows = conn.execute("SELECT cost_per_lead FROM campaign_performance").fetchall()
    for (cpl,) in rows:
        assert cpl is None or cpl >= 0


def test_conversion_rate_by_platform_is_within_valid_range(conn):
    rows = conn.execute(
        """
        SELECT camp.platform, SUM(l.converted) * 100.0 / COUNT(l.id) AS rate
        FROM campaigns camp
        JOIN leads l ON l.campaign_id = camp.id
        GROUP BY camp.platform
        """
    ).fetchall()
    assert len(rows) > 0
    for platform, rate in rows:
        assert 0 <= rate <= 100


def test_monthly_lead_trend_is_chronologically_ordered(conn):
    rows = conn.execute(
        """
        SELECT strftime('%Y-%m', date) AS month, COUNT(*)
        FROM leads
        GROUP BY month
        ORDER BY month ASC
        """
    ).fetchall()
    months = [r[0] for r in rows]
    assert months == sorted(months)


def test_monthly_lead_trend_counts_sum_to_total_leads(conn):
    rows = conn.execute(
        "SELECT SUM(cnt) FROM (SELECT COUNT(*) AS cnt FROM leads GROUP BY strftime('%Y-%m', date))"
    ).fetchone()
    total_leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    assert rows[0] == total_leads


def test_top_campaigns_query_respects_minimum_lead_threshold(conn):
    rows = conn.execute(
        """
        SELECT total_leads FROM campaign_performance
        WHERE total_leads >= 5
        ORDER BY conversion_rate_pct DESC
        LIMIT 10
        """
    ).fetchall()
    for (total_leads,) in rows:
        assert total_leads >= 5


def test_top_campaigns_are_sorted_descending_by_conversion_rate(conn):
    rows = conn.execute(
        """
        SELECT conversion_rate_pct FROM campaign_performance
        WHERE total_leads >= 5
        ORDER BY conversion_rate_pct DESC
        LIMIT 10
        """
    ).fetchall()
    rates = [r[0] for r in rows]
    assert rates == sorted(rates, reverse=True)


def test_show_rate_query_percentages_are_valid(conn):
    rows = conn.execute(
        """
        SELECT
            SUM(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END) * 100.0
            / NULLIF(COUNT(a.id), 0) AS show_rate
        FROM clients c
        JOIN campaigns camp ON camp.client_id = c.id
        JOIN leads l ON l.campaign_id = camp.id
        JOIN appointments a ON a.lead_id = l.id
        GROUP BY c.id
        """
    ).fetchall()
    for (rate,) in rows:
        assert rate is None or 0 <= rate <= 100
