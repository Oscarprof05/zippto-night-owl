-- 01_clean.sql : build clean tables from raw CSVs (DuckDB)
-- Run from repo root:  duckdb zippto.duckdb < sql/01_clean.sql

CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/orders.csv', all_varchar=true, header=true);

-- 1) Fix city spellings  2) convert UTC (legacy_pos, ends in 'Z') to IST
CREATE OR REPLACE TABLE orders_norm AS
SELECT
  order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
  END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL 330 MINUTE
       ELSE CAST(created_at AS TIMESTAMP) END                        AS created_ist,
  created_at LIKE '%Z'                                               AS was_utc,
  source_system, status,
  CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, NULLIF(promo_code,'') AS promo_code,
  CAST(promised_minutes AS INT) AS promised_minutes,
  TRY_CAST(NULLIF(delivered_minutes,'') AS DOUBLE) AS delivered_minutes,
  is_test = 'True' AS is_test
FROM raw_orders;

-- 3) De-duplicate. The same order appears twice when it was logged by BOTH
--    systems (app in IST, legacy_pos in UTC) or copied twice. After fixing city
--    and timezone the copies are identical, so keep one row per order_id.
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * EXCLUDE (rn) FROM (
  SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY source_system) AS rn
  FROM orders_norm) WHERE rn = 1;

-- 4) Remove test orders (is_test = True, customer C_TEST_QA, order_id 'T...')
CREATE OR REPLACE TABLE orders_clean AS
SELECT *,
  hour(created_ist) < 4                                  AS is_night,   -- 00:00-03:59 IST
  created_ist >= TIMESTAMP '2026-09-28 00:00:00'         AS since_launch,
  CAST(created_ist AS DATE)                              AS order_date
FROM orders_dedup WHERE NOT is_test;

-- Delivered orders = the base for every metric
CREATE OR REPLACE VIEW delivered AS
SELECT * FROM orders_clean WHERE status = 'DELIVERED';

-- Refund rows are negative GMV with order_id '<parent>-R'. Attach them to the
-- parent order so they inherit its city, night/day flag and launch period.
CREATE OR REPLACE VIEW refunds AS
SELECT d.order_id, d.city, d.is_night, d.since_launch, -r.gmv AS refund_amount
FROM orders_clean r
JOIN delivered d ON d.order_id = substr(r.order_id, 1, length(r.order_id) - 2)
WHERE r.status = 'REFUNDED';
