# HR Hiring Trends Analyzer

A Python + SQL pipeline that ingests recruiting data into an **SQLite** database, computes department-level KPIs using SQL views, and produces publication-ready charts — mirroring the reporting models a People Analytics team builds at scale.

## What it does

| Feature | Detail |
|---|---|
| **Data ingestion** | Generates 800 synthetic candidate records and loads them into SQLite |
| **SQL views** | `dept_kpis`, `source_effectiveness`, `quarterly_trend` — reusable KPI models |
| **KPI computation** | Time-to-hire, offer acceptance rate, conversion rate, source ROI |
| **Visualizations** | 3 charts exported to `output/` |
| **Interactive SQL** | `--query` flag opens a live SQL REPL against the database |

## Quickstart

```bash
# Install dependencies
pip install pandas matplotlib seaborn numpy

# Run full analysis
python hiring_trends.py

# Drop into interactive SQL mode
python hiring_trends.py --query
```

## Output

Running the script produces:

- `hiring_data.db` — SQLite database with raw data + 3 KPI views
- `output/dept_kpis.png` — Hires & time-to-hire by department
- `output/source_effectiveness.png` — Applicants vs hires by sourcing channel
- `output/quarterly_trend.png` — Hiring volume over time

## Key SQL patterns used

```sql
-- Offer acceptance rate per department
SELECT department,
       ROUND(100.0 * SUM(offer_accepted) / NULLIF(SUM(reached_offer), 0), 1) AS accept_rate_pct
FROM candidates
GROUP BY department;
```

## Skills demonstrated

- **Python**: data generation, pandas, matplotlib/seaborn visualization
- **SQL**: aggregations, NULLIF guards, GROUP BY, views, SQLite integration
- **People Analytics**: recruiting KPIs (TTH, OAR, conversion funnel)
- **Data engineering**: pipeline from raw data → structured DB → views → charts
