"""
analysis.py

Connects to client_performance.db, runs the analytical queries from
queries.sql, computes descriptive statistics, and generates charts
summarizing campaign performance across clients and platforms.

Run:
    python analysis.py

Outputs:
    charts/cost_per_lead_by_client.png
    charts/conversion_trend.png
    Printed summary statistics to stdout.
"""

import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # headless rendering, no display required
import matplotlib.pyplot as plt
import pandas as pd

DB_PATH = "data/client_performance.db"
QUERIES_PATH = "queries.sql"
CHARTS_DIR = Path("charts")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    # Load the view + all named queries defined in queries.sql so the view
    # (campaign_performance) is available to this session.
    with open(QUERIES_PATH, "r") as f:
        conn.executescript(f.read())
    return conn


def cost_per_lead_by_client(conn: sqlite3.Connection) -> pd.DataFrame:
    """Total leads, spend, and cost-per-lead for each client."""
    query = """
        SELECT
            c.name AS client_name,
            COUNT(l.id) AS total_leads,
            ROUND(SUM(l.cost), 2) AS total_spend,
            ROUND(SUM(l.cost) * 1.0 / COUNT(l.id), 2) AS cost_per_lead
        FROM clients c
        JOIN campaigns camp ON camp.client_id = c.id
        JOIN leads l ON l.campaign_id = camp.id
        GROUP BY c.id
        ORDER BY cost_per_lead ASC
    """
    return pd.read_sql_query(query, conn)


def conversion_rate_by_platform(conn: sqlite3.Connection) -> pd.DataFrame:
    """Lead-to-conversion rate for each ad platform."""
    query = """
        SELECT
            camp.platform,
            COUNT(l.id) AS total_leads,
            SUM(l.converted) AS converted_leads,
            ROUND(SUM(l.converted) * 100.0 / COUNT(l.id), 1) AS conversion_rate_pct
        FROM campaigns camp
        JOIN leads l ON l.campaign_id = camp.id
        GROUP BY camp.platform
        ORDER BY conversion_rate_pct DESC
    """
    return pd.read_sql_query(query, conn)


def monthly_lead_trend(conn: sqlite3.Connection) -> pd.DataFrame:
    """Total and converted lead volume by calendar month."""
    query = """
        SELECT
            strftime('%Y-%m', l.date) AS month,
            COUNT(*) AS lead_count,
            SUM(l.converted) AS converted_count
        FROM leads l
        GROUP BY month
        ORDER BY month ASC
    """
    return pd.read_sql_query(query, conn)


def top_campaigns(conn: sqlite3.Connection, min_leads: int = 5, limit: int = 10) -> pd.DataFrame:
    """Best-converting campaigns with at least `min_leads` leads."""
    query = f"""
        SELECT
            client_name,
            platform,
            campaign_start,
            total_leads,
            converted_leads,
            conversion_rate_pct,
            cost_per_lead
        FROM campaign_performance
        WHERE total_leads >= {min_leads}
        ORDER BY conversion_rate_pct DESC, cost_per_lead ASC
        LIMIT {limit}
    """
    return pd.read_sql_query(query, conn)


def descriptive_stats(cpl_df: pd.DataFrame, conv_df: pd.DataFrame) -> dict:
    """Summary statistics used in the README / reporting layer."""
    stats = {
        "mean_cost_per_lead": round(cpl_df["cost_per_lead"].mean(), 2),
        "median_cost_per_lead": round(cpl_df["cost_per_lead"].median(), 2),
        "std_cost_per_lead": round(cpl_df["cost_per_lead"].std(), 2),
        "min_cost_per_lead": round(cpl_df["cost_per_lead"].min(), 2),
        "max_cost_per_lead": round(cpl_df["cost_per_lead"].max(), 2),
        "mean_conversion_rate_pct": round(conv_df["conversion_rate_pct"].mean(), 1),
        "median_conversion_rate_pct": round(conv_df["conversion_rate_pct"].median(), 1),
    }
    return stats


def chart_cost_per_lead_by_client(cpl_df: pd.DataFrame, out_path: Path) -> None:
    """Bar chart: cost-per-lead for each client, cheapest to most expensive."""
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ordered = cpl_df.sort_values("cost_per_lead")
    ax.bar(ordered["client_name"], ordered["cost_per_lead"], color="#2f5aa8")
    ax.set_title("Cost Per Lead by Client")
    ax.set_ylabel("Cost per lead (USD)")
    ax.set_xlabel("Client")
    ax.tick_params(axis="x", rotation=45)
    for label in ax.get_xticklabels():
        label.set_ha("right")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def chart_conversion_trend(trend_df: pd.DataFrame, out_path: Path) -> None:
    """Line chart: monthly lead volume vs. converted leads over time."""
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.plot(trend_df["month"], trend_df["lead_count"], marker="o", label="Total leads", color="#2f5aa8")
    ax.plot(trend_df["month"], trend_df["converted_count"], marker="o", label="Converted leads", color="#c0392b")
    ax.set_title("Monthly Lead Volume vs. Conversions")
    ax.set_ylabel("Leads")
    ax.set_xlabel("Month")
    ax.tick_params(axis="x", rotation=45)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main():
    CHARTS_DIR.mkdir(exist_ok=True)
    conn = get_connection()

    cpl_df = cost_per_lead_by_client(conn)
    conv_df = conversion_rate_by_platform(conn)
    trend_df = monthly_lead_trend(conn)
    top_df = top_campaigns(conn)

    print("=== Cost Per Lead by Client ===")
    print(cpl_df.to_string(index=False))
    print()

    print("=== Conversion Rate by Platform ===")
    print(conv_df.to_string(index=False))
    print()

    print("=== Monthly Lead Volume Trend ===")
    print(trend_df.to_string(index=False))
    print()

    print("=== Top Performing Campaigns (min 5 leads) ===")
    print(top_df.to_string(index=False))
    print()

    stats = descriptive_stats(cpl_df, conv_df)
    print("=== Descriptive Statistics ===")
    for k, v in stats.items():
        print(f"{k}: {v}")
    print()

    chart_cost_per_lead_by_client(cpl_df, CHARTS_DIR / "cost_per_lead_by_client.png")
    chart_conversion_trend(trend_df, CHARTS_DIR / "conversion_trend.png")
    print(f"Charts written to {CHARTS_DIR}/")

    conn.close()


if __name__ == "__main__":
    main()
