"""Export the cleaned, costed orders the dashboard reads (keeps the app fast and
guarantees the dashboard uses exactly the same numbers as the SQL answers).
Run after run_answers.py and analysis/experiment.py."""
import duckdb, re, os

con = duckdb.connect('zippto.duckdb')
for s in [x for x in re.sub(r'--[^\n]*', '', open('sql/03_unit_economics.sql').read()).split(';') if x.strip()]:
    con.execute(s)
os.makedirs('dashboard_data', exist_ok=True)
con.execute("""
COPY (
  SELECT e.order_id, e.customer_id, e.store_id, e.city, e.created_ist, e.order_date,
         date_trunc('week', e.order_date)::DATE AS week_start,
         hour(e.created_ist) AS hour,
         CASE WHEN hour(e.created_ist) < 4  THEN 'Night (00-04)'
              WHEN hour(e.created_ist) < 12 THEN 'Morning (06-12)'
              WHEN hour(e.created_ist) < 17 THEN 'Afternoon (12-17)'
              WHEN hour(e.created_ist) < 22 THEN 'Evening (17-22)'
              ELSE 'Late evening (22-24)' END AS hour_band,
         e.is_night, e.since_launch, e.gmv, e.discount, e.delivery_fee, e.promo_code,
         (e.delivered_minutes <= e.promised_minutes) AS on_time,
         e.net_revenue, e.rider_cost, e.packaging_cost, e.store_cost_alloc,
         e.net_revenue - e.rider_cost - e.packaging_cost - e.store_cost_alloc AS contribution_margin,
         coalesce(r.refund_amount, 0) AS refund_amount,
         coalesce(a.experiment_group, 'unassigned') AS experiment_group
  FROM order_economics e
  LEFT JOIN refunds r USING (order_id)
  LEFT JOIN read_csv('data/experiment_assignment.csv') a USING (customer_id)
) TO 'dashboard_data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
for t in ['m2_by_band', 'm2_city_band', 'm2_night_breakeven']:
    con.execute(f"COPY {t} TO 'dashboard_data/{t}.csv' (HEADER)")
print(con.execute("SELECT count(*), sum(contribution_margin) FROM 'dashboard_data/orders.parquet'").fetchall())

# experiment and forecast outputs used by the dashboard
import shutil, glob
for f in glob.glob('outputs/experiment_*.csv') + glob.glob('outputs/forecast_*.csv'):
    shutil.copy(f, 'dashboard_data/')
