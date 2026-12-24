"""Bonus: do night users order more during the day too?
Naive comparison is biased (heavy users are more likely to try nights), so compare the
CHANGE in day orders per week, before vs after launch (difference-in-differences)."""
import duckdb
con = duckdb.connect('zippto.duckdb')
df = con.execute("""
WITH u AS (
  SELECT customer_id,
         bool_or(is_night AND since_launch) AS night_user,
         count(*) FILTER (WHERE NOT is_night AND NOT since_launch) / 8.0 AS day_per_week_before,
         count(*) FILTER (WHERE NOT is_night AND since_launch) / 8.0     AS day_per_week_after
  FROM delivered GROUP BY 1)
SELECT CASE WHEN night_user THEN 'Night users' ELSE 'Day-only users' END AS segment,
       count(*) customers,
       round(avg(day_per_week_before), 3) day_orders_per_week_before,
       round(avg(day_per_week_after), 3)  day_orders_per_week_after,
       round(avg(day_per_week_after - day_per_week_before), 3) change
FROM u GROUP BY 1 ORDER BY 1 DESC""").fetchdf()
did = df.loc[df.segment == 'Night users', 'change'].item() - df.loc[df.segment == 'Day-only users', 'change'].item()
df.to_csv('outputs/bonus_night_users_day.csv', index=False)
print(df.to_string(index=False))
print(f'Difference-in-differences: {did:+.3f} day orders per week')
