-- 02_answers.sql : the 12 business questions (run after 01_clean.sql)
-- Definitions: night = 00:00-03:59 IST; since launch = created_ist >= 2026-09-28 00:00 IST;
-- base = cleaned DELIVERED orders; refunds attached to their parent order.

-- Cost inputs (cost_sheet.json, cost_rider_by_hour.csv)
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/stores.csv', header=true);
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('data/experiment_assignment.csv', header=true);

-- Night store cost: every night-enabled store, every night since launch (28 Sep .. 22 Nov = 56 nights),
-- Rs 2300 each, INCLUDING store-nights with no orders, spread over that store-night's orders.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, n.night_date, 2300.0 AS store_cost,
       count(d.order_id) AS night_orders
FROM stores s
CROSS JOIN (SELECT range::DATE AS night_date FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY)) n
LEFT JOIN delivered d ON d.store_id = s.store_id AND d.order_date = n.night_date AND d.is_night
WHERE s.night_enabled
GROUP BY ALL;

-- Per-order unit economics
CREATE OR REPLACE TABLE order_economics AS
SELECT d.*,
       0.22 * (d.gmv - d.discount) + d.delivery_fee         AS net_revenue,
       rc.rider_cost_per_order                               AS rider_cost,
       7.0                                                   AS packaging_cost,
       CASE WHEN d.is_night THEN sn.store_cost / sn.night_orders ELSE 0 END AS store_cost_alloc
FROM delivered d
JOIN rider_cost rc ON rc.hour = hour(d.created_ist)
LEFT JOIN store_nights sn ON d.is_night AND sn.store_id = d.store_id AND sn.night_date = d.order_date;

-- Q1 delivered orders after cleaning (all 16 weeks)
SELECT 'Q1' q, count(*) AS delivered_orders FROM delivered;

-- Q2 net GMV by city since launch, ranked
SELECT 'Q2' q, d.city,
       round(sum(d.gmv) - coalesce(max(r.refunded),0), 2) AS net_gmv,
       rank() OVER (ORDER BY sum(d.gmv) - coalesce(max(r.refunded),0) DESC) AS rnk
FROM delivered d
LEFT JOIN (SELECT city, sum(refund_amount) refunded FROM refunds WHERE since_launch GROUP BY city) r USING (city)
WHERE d.since_launch GROUP BY d.city ORDER BY rnk;

-- Q3 night share of orders since launch
SELECT 'Q3' q, round(100.0 * avg(is_night::INT), 2) AS night_share_pct FROM delivered WHERE since_launch;

-- Q4 AOV night vs day since launch
SELECT 'Q4' q, CASE WHEN is_night THEN 'night' ELSE 'day' END band, round(avg(gmv),2) AS aov
FROM delivered WHERE since_launch GROUP BY 2 ORDER BY 2 DESC;

-- Q5 on-time % since launch
SELECT 'Q5' q, CASE WHEN is_night THEN 'night' ELSE 'day' END band,
       round(100.0 * avg((delivered_minutes <= promised_minutes)::INT), 2) AS on_time_pct
FROM delivered WHERE since_launch GROUP BY 2 ORDER BY 2 DESC;

-- Q6 contribution margin per order since launch.
-- Night store cost is taken as the FULL cost of all store-nights (incl. empty ones) / night orders.
SELECT 'Q6' q, band, round(cm_total / orders, 2) AS cm_per_order FROM (
  SELECT 'night' band,
         sum(net_revenue - rider_cost - packaging_cost)
           - (SELECT sum(store_cost) FROM store_nights) AS cm_total,
         count(*) orders
  FROM order_economics WHERE since_launch AND is_night
  UNION ALL
  SELECT 'day', sum(net_revenue - rider_cost - packaging_cost), count(*)
  FROM order_economics WHERE since_launch AND NOT is_night);

-- Q7 city with most negative CM per night order
SELECT 'Q7' q, e.city,
       round((sum(net_revenue - rider_cost - packaging_cost) - max(sc.cost)) / count(*), 2) AS cm_per_night_order
FROM order_economics e
JOIN (SELECT city, sum(store_cost) cost FROM store_nights GROUP BY city) sc USING (city)
WHERE since_launch AND is_night GROUP BY e.city ORDER BY 3;

-- Q8 night repeat rate since launch
SELECT 'Q8' q, round(100.0 * avg((n >= 2)::INT), 2) AS night_repeat_pct, count(*) AS night_customers FROM (
  SELECT customer_id, count(*) n FROM delivered WHERE since_launch AND is_night GROUP BY 1);

-- Q9 refund rate (refunded GMV / GMV) since launch
SELECT 'Q9' q, CASE WHEN d.is_night THEN 'night' ELSE 'day' END band,
       round(100.0 * coalesce(sum(r.refund_amount),0) / sum(d.gmv), 2) AS refund_rate_pct
FROM delivered d LEFT JOIN refunds r USING (order_id)
WHERE d.since_launch GROUP BY 2 ORDER BY 2 DESC;

-- Q10 duplicate order rows removed
SELECT 'Q10' q, (SELECT count(*) FROM orders_norm) - (SELECT count(*) FROM orders_dedup) AS duplicate_rows_removed;

-- Q11 raw rows stamped in UTC
SELECT 'Q11' q, count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12 experiment: night orders per assigned user since launch, and % lift
SELECT 'Q12' q, experiment_group, users, night_orders, round(night_orders / users, 4) AS per_user,
       round(100.0 * (night_orders / users) / (min(night_orders / users) FILTER (WHERE experiment_group='control') OVER () ) - 100, 2) AS lift_pct
FROM (
  SELECT a.experiment_group, count(DISTINCT a.customer_id) users,
         count(d.order_id) night_orders
  FROM assignment a
  LEFT JOIN delivered d ON d.customer_id = a.customer_id AND d.since_launch AND d.is_night
  GROUP BY 1) ORDER BY 1;
