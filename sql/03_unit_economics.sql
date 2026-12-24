-- 03_unit_economics.sql : M2 contribution margin by hour band and city (since launch)
-- Night store cost is allocated to night orders (full cost of every store-night, incl. empty ones).

CREATE OR REPLACE VIEW order_bands AS
SELECT *,
  CASE WHEN hour(created_ist) < 4  THEN '1 Night (00-04)'
       WHEN hour(created_ist) < 12 THEN '2 Morning (06-12)'
       WHEN hour(created_ist) < 17 THEN '3 Afternoon (12-17)'
       WHEN hour(created_ist) < 22 THEN '4 Evening (17-22)'
       ELSE '5 Late evening (22-24)' END AS hour_band
FROM order_economics WHERE since_launch;

-- Margin waterfall per order by hour band
CREATE OR REPLACE TABLE m2_by_band AS
SELECT hour_band, count(*) orders,
  round(avg(gmv),2) aov,
  round(avg(net_revenue),2) net_revenue,
  round(avg(rider_cost),2) rider,
  round(avg(packaging_cost),2) packaging,
  round(sum(store_cost_alloc)/count(*),2) store_cost,
  round(avg(net_revenue - rider_cost - packaging_cost - store_cost_alloc),2) cm_per_order,
  round(sum(net_revenue - rider_cost - packaging_cost - store_cost_alloc),0) cm_total
FROM order_bands GROUP BY 1 ORDER BY 1;

-- City x band
CREATE OR REPLACE TABLE m2_city_band AS
SELECT city, hour_band, count(*) orders,
  round(avg(net_revenue - rider_cost - packaging_cost - store_cost_alloc),2) cm_per_order
FROM order_bands GROUP BY 1,2 ORDER BY 1,2;

-- Night break-even by city: how many orders per store-night are needed?
CREATE OR REPLACE TABLE m2_night_breakeven AS
SELECT b.city,
  count(*) night_orders,
  max(sn.store_nights) store_nights,
  round(count(*) / max(sn.store_nights), 1) orders_per_store_night,
  round(avg(net_revenue - rider_cost - packaging_cost), 2) cm_before_store_cost,
  round(2300 / avg(net_revenue - rider_cost - packaging_cost), 1) breakeven_orders_per_store_night,
  round(avg(net_revenue - rider_cost - packaging_cost - store_cost_alloc), 2) cm_after_store_cost
FROM order_bands b
JOIN (SELECT city, count(*) store_nights FROM store_nights GROUP BY 1) sn USING (city)
WHERE hour_band LIKE '1%' GROUP BY 1
UNION ALL
SELECT 'All cities', count(*), (SELECT count(*) FROM store_nights),
  round(count(*) / (SELECT count(*) FROM store_nights), 1),
  round(avg(net_revenue - rider_cost - packaging_cost), 2),
  round(2300 / avg(net_revenue - rider_cost - packaging_cost), 1),
  round(avg(net_revenue - rider_cost - packaging_cost - store_cost_alloc), 2)
FROM order_bands WHERE hour_band LIKE '1%';
