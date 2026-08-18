"""
test_analysis.py

Validates that analysis.py's functions return correctly shaped, correctly
typed DataFrames and that computed statistics are sane. Uses os.chdir so
relative paths in analysis.py (data/, queries.sql) resolve correctly
regardless of where pytest is invoked from.
"""

import os
import sys

import pandas as pd
import pytest

PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture(autouse=True)
def _chdir_to_project_root():
    original_cwd = os.getcwd()
    os.chdir(PROJECT_ROOT)
    yield
    os.chdir(original_cwd)


@pytest.fixture
def conn():
    import analysis
    connection = analysis.get_connection()
    yield connection
    connection.close()


def test_cost_per_lead_by_client_returns_dataframe_with_expected_columns(conn):
    import analysis
    df = analysis.cost_per_lead_by_client(conn)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["client_name", "total_leads", "total_spend", "cost_per_lead"]
    assert len(df) > 0


def test_cost_per_lead_by_client_has_correct_dtypes(conn):
    import analysis
    df = analysis.cost_per_lead_by_client(conn)
    assert pd.api.types.is_numeric_dtype(df["total_leads"])
    assert pd.api.types.is_numeric_dtype(df["total_spend"])
    assert pd.api.types.is_numeric_dtype(df["cost_per_lead"])
    # pandas may back string columns with either a plain object dtype or,
    # on newer pandas builds, a dedicated StringDtype -- both are valid.
    assert pd.api.types.is_object_dtype(df["client_name"]) or pd.api.types.is_string_dtype(
        df["client_name"]
    )


def test_conversion_rate_by_platform_returns_expected_shape(conn):
    import analysis
    df = analysis.conversion_rate_by_platform(conn)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["platform", "total_leads", "converted_leads", "conversion_rate_pct"]
    assert len(df) > 0
    assert (df["conversion_rate_pct"] >= 0).all()
    assert (df["conversion_rate_pct"] <= 100).all()


def test_monthly_lead_trend_returns_expected_shape(conn):
    import analysis
    df = analysis.monthly_lead_trend(conn)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["month", "lead_count", "converted_count"]
    assert len(df) > 0
    assert (df["converted_count"] <= df["lead_count"]).all()


def test_top_campaigns_returns_at_most_limit_rows(conn):
    import analysis
    df = analysis.top_campaigns(conn, min_leads=5, limit=10)
    assert isinstance(df, pd.DataFrame)
    assert len(df) <= 10
    assert (df["total_leads"] >= 5).all()


def test_descriptive_stats_returns_expected_keys_and_types(conn):
    import analysis
    cpl_df = analysis.cost_per_lead_by_client(conn)
    conv_df = analysis.conversion_rate_by_platform(conn)
    stats = analysis.descriptive_stats(cpl_df, conv_df)

    expected_keys = {
        "mean_cost_per_lead",
        "median_cost_per_lead",
        "std_cost_per_lead",
        "min_cost_per_lead",
        "max_cost_per_lead",
        "mean_conversion_rate_pct",
        "median_conversion_rate_pct",
    }
    assert set(stats.keys()) == expected_keys
    for value in stats.values():
        assert isinstance(value, (int, float))

    assert stats["min_cost_per_lead"] <= stats["mean_cost_per_lead"] <= stats["max_cost_per_lead"]


def test_charts_are_generated(tmp_path, conn):
    import analysis
    cpl_df = analysis.cost_per_lead_by_client(conn)
    trend_df = analysis.monthly_lead_trend(conn)

    cpl_chart = tmp_path / "cpl.png"
    trend_chart = tmp_path / "trend.png"

    analysis.chart_cost_per_lead_by_client(cpl_df, cpl_chart)
    analysis.chart_conversion_trend(trend_df, trend_chart)

    assert cpl_chart.exists()
    assert trend_chart.exists()
    assert cpl_chart.stat().st_size > 0
    assert trend_chart.stat().st_size > 0
