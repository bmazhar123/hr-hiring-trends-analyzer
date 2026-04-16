"""
HR Hiring Trends Analyzer
=========================
Analyzes recruiting KPIs from an SQLite database of hiring data.
Computes time-to-hire, offer acceptance rates, source effectiveness,
and department-level pipeline metrics — the kind of reporting models
a People Analytics team at scale needs.

Usage:
    python hiring_trends.py           # runs full analysis + exports charts
    python hiring_trends.py --query   # drops into interactive SQL query mode
"""

import sqlite3
import argparse
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import numpy as np
from datetime import datetime, timedelta
import random
import os

# ── Reproducibility ──────────────────────────────────────────────────────────
random.seed(42)
np.random.seed(42)

DB_PATH = "hiring_data.db"
OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── 1. Generate synthetic hiring dataset and load into SQLite ─────────────────

DEPARTMENTS = ["Engineering", "Sales", "Marketing", "People Ops", "Finance", "Design"]
SOURCES = ["LinkedIn", "Referral", "Company Site", "Indeed", "University", "Agency"]
STAGES = ["Applied", "Phone Screen", "Technical", "Onsite", "Offer", "Hired", "Rejected"]
ROLES = {
    "Engineering": ["SWE I", "SWE II", "Senior SWE", "Staff Engineer", "Engineering Manager"],
    "Sales":       ["SDR", "AE", "Senior AE", "Sales Manager", "VP Sales"],
    "Marketing":   ["Content Writer", "Growth Analyst", "Brand Manager", "CMO"],
    "People Ops":  ["Recruiter", "HR Generalist", "People Partner", "CHRO"],
    "Finance":     ["Financial Analyst", "Accountant", "FP&A Manager", "CFO"],
    "Design":      ["UI Designer", "UX Researcher", "Product Designer", "Design Lead"],
}


def generate_candidates(n=800):
    records = []
    base_date = datetime(2023, 1, 1)
    for i in range(n):
        dept = random.choice(DEPARTMENTS)
        role = random.choice(ROLES[dept])
        source = random.choices(SOURCES, weights=[35, 20, 15, 15, 10, 5])[0]
        applied = base_date + timedelta(days=random.randint(0, 730))
        # time-to-hire varies by department
        base_days = {"Engineering": 45, "Sales": 28, "Marketing": 32,
                     "People Ops": 25, "Finance": 35, "Design": 38}[dept]
        days_to_hire = max(7, int(np.random.normal(base_days, 10)))
        hired_date = applied + timedelta(days=days_to_hire)
        # offer acceptance rate varies by source
        accept_prob = {"LinkedIn": 0.65, "Referral": 0.82, "Company Site": 0.70,
                       "Indeed": 0.58, "University": 0.75, "Agency": 0.60}[source]
        reached_offer = random.random() < 0.30   # 30% reach offer stage
        accepted = reached_offer and (random.random() < accept_prob)
        records.append({
            "candidate_id": i + 1,
            "department": dept,
            "role": role,
            "source": source,
            "applied_date": applied.strftime("%Y-%m-%d"),
            "hired_date": hired_date.strftime("%Y-%m-%d") if accepted else None,
            "days_to_hire": days_to_hire if accepted else None,
            "reached_offer": int(reached_offer),
            "offer_accepted": int(accepted),
            "year": applied.year,
            "quarter": f"Q{(applied.month - 1) // 3 + 1}",
        })
    return pd.DataFrame(records)


def setup_database():
    """Create SQLite DB, ingest synthetic data, create useful views."""
    df = generate_candidates(800)
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("candidates", conn, if_exists="replace", index=False)

    conn.executescript("""
        -- KPI view: per-department summary
        DROP VIEW IF EXISTS dept_kpis;
        CREATE VIEW dept_kpis AS
        SELECT
            department,
            COUNT(*)                                        AS total_applicants,
            SUM(reached_offer)                              AS offers_extended,
            SUM(offer_accepted)                             AS hires,
            ROUND(AVG(days_to_hire), 1)                     AS avg_days_to_hire,
            ROUND(100.0 * SUM(offer_accepted)
                  / NULLIF(SUM(reached_offer), 0), 1)       AS offer_accept_rate_pct,
            ROUND(100.0 * SUM(offer_accepted)
                  / COUNT(*), 2)                            AS conversion_rate_pct
        FROM candidates
        GROUP BY department;

        -- Source effectiveness view
        DROP VIEW IF EXISTS source_effectiveness;
        CREATE VIEW source_effectiveness AS
        SELECT
            source,
            COUNT(*)                                        AS applicants,
            SUM(offer_accepted)                             AS hires,
            ROUND(AVG(days_to_hire), 1)                     AS avg_days_to_hire,
            ROUND(100.0 * SUM(offer_accepted)
                  / NULLIF(SUM(reached_offer), 0), 1)       AS accept_rate_pct
        FROM candidates
        GROUP BY source
        ORDER BY hires DESC;

        -- Quarterly hiring trend
        DROP VIEW IF EXISTS quarterly_trend;
        CREATE VIEW quarterly_trend AS
        SELECT
            year,
            quarter,
            department,
            COUNT(*)        AS applicants,
            SUM(offer_accepted) AS hires
        FROM candidates
        GROUP BY year, quarter, department;
    """)
    conn.commit()
    return conn, df


# ── 2. Analysis functions ─────────────────────────────────────────────────────

def kpi_summary(conn):
    df = pd.read_sql("SELECT * FROM dept_kpis ORDER BY hires DESC", conn)
    print("\n── Department KPIs ─────────────────────────────────────────────")
    print(df.to_string(index=False))
    return df


def source_report(conn):
    df = pd.read_sql("SELECT * FROM source_effectiveness", conn)
    print("\n── Source Effectiveness ────────────────────────────────────────")
    print(df.to_string(index=False))
    return df


def quarterly_trend(conn):
    df = pd.read_sql("""
        SELECT year || '-' || quarter AS period,
               SUM(hires) AS total_hires
        FROM quarterly_trend
        GROUP BY period
        ORDER BY period
    """, conn)
    print("\n── Quarterly Hiring Trend ──────────────────────────────────────")
    print(df.to_string(index=False))
    return df


# ── 3. Visualization ──────────────────────────────────────────────────────────

PALETTE = ["#E31937", "#1C1C1E", "#3A3A3C", "#636366", "#AEAEB2", "#D1D1D6"]

def plot_dept_kpis(dept_df):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("People Analytics · Department KPIs", fontsize=14, fontweight="bold")

    # Hires per dept
    axes[0].barh(dept_df["department"], dept_df["hires"], color=PALETTE[0])
    axes[0].set_xlabel("Total Hires")
    axes[0].set_title("Hires by Department")
    axes[0].invert_yaxis()

    # Avg time-to-hire
    axes[1].barh(dept_df["department"], dept_df["avg_days_to_hire"], color=PALETTE[2])
    axes[1].set_xlabel("Days")
    axes[1].set_title("Avg Time-to-Hire (days)")
    axes[1].invert_yaxis()

    plt.tight_layout()
    path = f"{OUTPUT_DIR}/dept_kpis.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"  → saved {path}")


def plot_source_effectiveness(source_df):
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(source_df))
    width = 0.4
    ax.bar(x - width/2, source_df["applicants"], width, label="Applicants", color=PALETTE[2])
    ax.bar(x + width/2, source_df["hires"],      width, label="Hires",      color=PALETTE[0])
    ax.set_xticks(x)
    ax.set_xticklabels(source_df["source"], rotation=20, ha="right")
    ax.set_title("Source Effectiveness: Applicants vs Hires", fontweight="bold")
    ax.legend()
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    plt.tight_layout()
    path = f"{OUTPUT_DIR}/source_effectiveness.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"  → saved {path}")


def plot_quarterly_trend(trend_df):
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(trend_df["period"], trend_df["total_hires"], marker="o",
            color=PALETTE[0], linewidth=2.5)
    ax.fill_between(trend_df["period"], trend_df["total_hires"],
                    alpha=0.15, color=PALETTE[0])
    ax.set_title("Quarterly Hiring Trend (All Departments)", fontweight="bold")
    ax.set_xlabel("Period")
    ax.set_ylabel("Total Hires")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    path = f"{OUTPUT_DIR}/quarterly_trend.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"  → saved {path}")


# ── 4. Interactive SQL mode ───────────────────────────────────────────────────

def interactive_sql(conn):
    print("\nInteractive SQL mode — type 'exit' to quit.")
    print("Available tables/views: candidates, dept_kpis, source_effectiveness, quarterly_trend\n")
    while True:
        try:
            query = input("sql> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if query.lower() in ("exit", "quit", "q"):
            break
        if not query:
            continue
        try:
            df = pd.read_sql(query, conn)
            print(df.to_string(index=False))
        except Exception as e:
            print(f"Error: {e}")


# ── 5. Entry point ────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="HR Hiring Trends Analyzer")
    parser.add_argument("--query", action="store_true", help="Launch interactive SQL mode")
    args = parser.parse_args()

    print("Setting up database...")
    conn, _ = setup_database()

    dept_df   = kpi_summary(conn)
    source_df = source_report(conn)
    trend_df  = quarterly_trend(conn)

    print("\nGenerating charts...")
    plot_dept_kpis(dept_df)
    plot_source_effectiveness(source_df)
    plot_quarterly_trend(trend_df)

    if args.query:
        interactive_sql(conn)

    conn.close()
    print("\nDone. Check the output/ folder for charts.")


if __name__ == "__main__":
    main()
