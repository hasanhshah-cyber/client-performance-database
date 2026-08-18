"""
seed_data.py

Generates realistic, entirely SYNTHETIC demo data for the Client Performance
Database and loads it into client_performance.db. No real client, business,
or personal data is used anywhere in this project — every name, campaign,
and lead record below is fabricated for demonstration purposes only.

Run:
    python seed_data.py
"""

import random
import sqlite3
from datetime import date, timedelta

DB_PATH = "data/client_performance.db"
SCHEMA_PATH = "schema.sql"

random.seed(42)  # reproducible synthetic data across runs

# ---------------------------------------------------------------------------
# Synthetic client roster (fictional businesses, not real clients)
# ---------------------------------------------------------------------------
SYNTHETIC_CLIENTS = [
    ("Bright Path Dental",        "Healthcare",       "2025-11-03", "active"),
    ("Ironclad Roofing Co.",      "Home Services",     "2025-12-10", "active"),
    ("Summit Peak Plumbing",      "Home Services",     "2026-01-05", "active"),
    ("Lakeside Auto Detailing",   "Automotive",         "2026-01-15", "active"),
    ("Northgate Law Group",       "Legal",              "2026-02-01", "active"),
    ("Evergreen Landscaping",     "Home Services",       "2026-02-10", "paused"),
    ("Pinnacle Fitness Studio",   "Health & Wellness",   "2026-02-20", "active"),
    ("Maple & Co. Salon",         "Beauty",               "2026-03-01", "active"),
    ("Harborview HVAC",           "Home Services",         "2026-03-12", "churned"),
]

PLATFORMS = ["Meta", "Google", "TikTok"]

TODAY = date(2026, 8, 18)


def daterange_days(start: date, end: date):
    days = (end - start).days
    return [start + timedelta(days=i) for i in range(days + 1)]


def build_database():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    with open(SCHEMA_PATH, "r") as f:
        cur.executescript(f.read())

    # -- clients ------------------------------------------------------------
    client_ids = {}
    for name, industry, start_date, status in SYNTHETIC_CLIENTS:
        cur.execute(
            "INSERT INTO clients (name, industry, start_date, status) VALUES (?, ?, ?, ?)",
            (name, industry, start_date, status),
        )
        client_ids[name] = cur.lastrowid

    # -- campaigns ------------------------------------------------------------
    # Each client gets 1-3 campaigns across different platforms.
    campaign_rows = []  # (campaign_id, client_id, platform, start_date, base_cost_per_lead)
    for name, industry, start_date, status in SYNTHETIC_CLIENTS:
        cid = client_ids[name]
        n_campaigns = random.randint(1, 3)
        chosen_platforms = random.sample(PLATFORMS, k=min(n_campaigns, len(PLATFORMS)))
        client_start = date.fromisoformat(start_date)

        for i, platform in enumerate(chosen_platforms):
            # stagger campaign starts a bit after the client signs
            campaign_start = client_start + timedelta(days=random.randint(3, 20) + i * 25)
            if campaign_start > TODAY:
                campaign_start = client_start + timedelta(days=3)

            budget = round(random.uniform(600, 4000), 2)

            cur.execute(
                "INSERT INTO campaigns (client_id, platform, start_date, budget) VALUES (?, ?, ?, ?)",
                (cid, platform, campaign_start.isoformat(), budget),
            )
            campaign_id = cur.lastrowid

            # Platform-driven baseline cost-per-lead and conversion rate,
            # with per-campaign noise so it doesn't look too clean.
            platform_baseline = {
                "Meta": (18, 0.34),
                "Google": (27, 0.41),
                "TikTok": (14, 0.22),
            }
            base_cpl, base_conv = platform_baseline[platform]
            cpl_noise = random.uniform(0.8, 1.3)
            conv_noise = random.uniform(0.75, 1.25)

            campaign_rows.append(
                {
                    "id": campaign_id,
                    "client_id": cid,
                    "platform": platform,
                    "start_date": campaign_start,
                    "cpl": max(6, base_cpl * cpl_noise),
                    "conv_rate": min(0.65, max(0.08, base_conv * conv_noise)),
                }
            )

    # -- leads + appointments -------------------------------------------------
    lead_count = 0
    for camp in campaign_rows:
        # Each campaign runs from its start date up to "today", generating
        # a handful of leads per active week.
        active_days = daterange_days(camp["start_date"], TODAY)
        if not active_days:
            continue

        # Roughly 1-2 leads per week of campaign runtime.
        n_weeks = max(1, len(active_days) // 7)
        n_leads = random.randint(1, 2) * n_weeks
        n_leads = min(n_leads, 25)  # cap so no single campaign dominates

        for _ in range(n_leads):
            lead_date = random.choice(active_days)
            cost = round(max(4.0, random.gauss(camp["cpl"], camp["cpl"] * 0.25)), 2)
            converted = 1 if random.random() < camp["conv_rate"] else 0

            cur.execute(
                "INSERT INTO leads (campaign_id, date, cost, converted) VALUES (?, ?, ?, ?)",
                (camp["id"], lead_date.isoformat(), cost, converted),
            )
            lead_id = cur.lastrowid
            lead_count += 1

            if converted:
                appt_date = lead_date + timedelta(days=random.randint(1, 10))
                if appt_date > TODAY:
                    appt_date = TODAY
                status_roll = random.random()
                if appt_date >= TODAY:
                    appt_status = "scheduled"
                elif status_roll < 0.72:
                    appt_status = "completed"
                elif status_roll < 0.88:
                    appt_status = "no_show"
                else:
                    appt_status = "cancelled"

                cur.execute(
                    "INSERT INTO appointments (lead_id, date, status) VALUES (?, ?, ?)",
                    (lead_id, appt_date.isoformat(), appt_status),
                )

    conn.commit()

    cur.execute("SELECT COUNT(*) FROM leads")
    total_leads = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM appointments")
    total_appts = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM campaigns")
    total_campaigns = cur.fetchone()[0]

    print(f"Clients seeded:     {len(SYNTHETIC_CLIENTS)}")
    print(f"Campaigns seeded:   {total_campaigns}")
    print(f"Leads seeded:       {total_leads}")
    print(f"Appointments seeded:{total_appts}")

    conn.close()


if __name__ == "__main__":
    import os

    os.makedirs("data", exist_ok=True)
    build_database()
