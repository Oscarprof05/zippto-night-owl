"""M4 Experiment readout: free night delivery vs control.

Unit of randomisation = customer, so every metric is computed PER ASSIGNED USER
and uncertainty comes from a bootstrap over users (2,000 resamples).
Run after run_answers.py (needs zippto.duckdb).  Writes outputs/experiment_*.csv"""
import duckdb, numpy as np, pandas as pd
from scipy import stats

con = duckdb.connect('zippto.duckdb')
rng = np.random.default_rng(42)
B = 2000

# ---- one row per assigned user: pre-launch and post-launch behaviour ----------
users = con.execute("""
WITH a AS (SELECT customer_id, experiment_group FROM read_csv('data/experiment_assignment.csv')),
c AS (SELECT customer_id, city AS home_city, signup_date FROM read_csv('data/customers.csv')),
o AS (
  SELECT e.customer_id,
         count(*) FILTER (WHERE NOT since_launch)                         AS pre_orders,
         sum(gmv) FILTER (WHERE NOT since_launch)                         AS pre_gmv,
         count(*) FILTER (WHERE since_launch AND is_night)                AS night_orders,
         sum(gmv) FILTER (WHERE since_launch AND is_night)                AS night_gmv,
         sum(net_revenue - rider_cost - packaging_cost)
             FILTER (WHERE since_launch AND is_night)                     AS night_margin_ex_store,
         count(*) FILTER (WHERE since_launch AND NOT is_night)            AS day_orders,
         sum(net_revenue - rider_cost - packaging_cost)
             FILTER (WHERE since_launch AND NOT is_night)                 AS day_margin
  FROM order_economics e GROUP BY 1)
SELECT a.*, c.home_city, c.signup_date,
       coalesce(pre_orders,0) pre_orders, coalesce(pre_gmv,0) pre_gmv,
       coalesce(night_orders,0) night_orders, coalesce(night_gmv,0) night_gmv,
       coalesce(night_margin_ex_store,0) night_margin, coalesce(day_orders,0) day_orders,
       coalesce(day_margin,0) day_margin
FROM a LEFT JOIN c USING (customer_id) LEFT JOIN o USING (customer_id)
""").fetchdf()
users['converted'] = (users.night_orders > 0).astype(int)
users['total_margin'] = users.night_margin + users.day_margin
T = users[users.experiment_group == 'free_delivery']
C = users[users.experiment_group == 'control']

# ---- 1. Randomisation checks -----------------------------------------------
n_t, n_c = len(T), len(C)
srm_p = stats.chisquare([n_t, n_c]).pvalue
city_tab = pd.crosstab(users.experiment_group, users.home_city)
city_p = stats.chi2_contingency(city_tab)[1]
balance = []
for col, label in [('pre_orders', 'Orders per user, weeks 1-8 (before launch)'),
                   ('pre_gmv', 'GMV per user, weeks 1-8 (before launch)')]:
    p = stats.ttest_ind(T[col], C[col], equal_var=False).pvalue
    balance.append((label, T[col].mean(), C[col].mean(), p))
signup_p = stats.ttest_ind(pd.to_datetime(T.signup_date).astype('int64'),
                           pd.to_datetime(C.signup_date).astype('int64'), equal_var=False).pvalue
rand = pd.DataFrame(
    [('Users assigned (sample-ratio check, chi-square)', n_t, n_c, srm_p),
     ('Home-city mix (chi-square)', None, None, city_p),
     ('Signup date (t-test)', None, None, signup_p)] + balance,
    columns=['check', 'free_delivery', 'control', 'p_value'])

# ---- 2. Effects with bootstrap CIs (resampling users) ------------------------
def effect(name, num, den=None):
    """num/den are column names; metric = sum(num)/sum(den) (den=None -> per assigned user)."""
    t_num, c_num = T[num].to_numpy(float), C[num].to_numpy(float)
    t_den = T[den].to_numpy(float) if den else np.ones(len(T))
    c_den = C[den].to_numpy(float) if den else np.ones(len(C))
    mt, mc = t_num.sum() / t_den.sum(), c_num.sum() / c_den.sum()
    ti = rng.integers(0, len(T), (B, len(T)))
    ci = rng.integers(0, len(C), (B, len(C)))
    bt = t_num[ti].sum(1) / t_den[ti].sum(1)
    bc = c_num[ci].sum(1) / c_den[ci].sum(1)
    diff = bt - bc
    lift = 100 * (bt / bc - 1)
    p = 2 * min((diff <= 0).mean(), (diff >= 0).mean())
    return dict(metric=name, free_delivery=mt, control=mc, abs_diff=mt - mc,
                diff_ci_low=np.percentile(diff, 2.5), diff_ci_high=np.percentile(diff, 97.5),
                lift_pct=100 * (mt / mc - 1),
                lift_ci_low=np.percentile(lift, 2.5), lift_ci_high=np.percentile(lift, 97.5),
                p_value=max(p, 1 / B))

eff = pd.DataFrame([
    effect('Conversion: % of users with 1+ night order', 'converted'),
    effect('Frequency: night orders per assigned user', 'night_orders'),
    effect('Frequency among converters: night orders per night customer', 'night_orders', 'converted'),
    effect('Night AOV (GMV per night order)', 'night_gmv', 'night_orders'),
    effect('Night margin per night order (before store cost)', 'night_margin', 'night_orders'),
    effect('Night margin per assigned user (before store cost)', 'night_margin'),
    effect('Day orders per assigned user (cannibalisation check)', 'day_orders'),
    effect('Total margin per assigned user, day + night (before store cost)', 'total_margin'),
])
eff.loc[eff.metric.str.startswith('Conversion'), ['free_delivery', 'control', 'abs_diff', 'diff_ci_low', 'diff_ci_high']] *= 100

# ---- 3. Novelty check: lift week by week ------------------------------------
weekly = con.execute("""
SELECT a.experiment_group,
       1 + date_diff('day', DATE '2026-09-28', e.order_date) // 7 AS week_since_launch,
       count(*) AS night_orders
FROM order_economics e JOIN read_csv('data/experiment_assignment.csv') a USING (customer_id)
WHERE e.since_launch AND e.is_night GROUP BY ALL ORDER BY 2, 1""").fetchdf()
weekly = weekly.pivot(index='week_since_launch', columns='experiment_group', values='night_orders')
weekly['free_per_1000_users'] = 1000 * weekly.free_delivery / n_t
weekly['control_per_1000_users'] = 1000 * weekly.control / n_c
weekly['lift_pct'] = 100 * (weekly.free_per_1000_users / weekly.control_per_1000_users - 1)
slope = stats.linregress(weekly.index, weekly.lift_pct)

rand.to_csv('outputs/experiment_randomisation.csv', index=False)
eff.to_csv('outputs/experiment_effects.csv', index=False)
weekly.reset_index().to_csv('outputs/experiment_weekly.csv', index=False)

pd.set_option('display.width', 250)
print(rand.round(4).to_string(index=False), '\n')
print(eff.round(3).to_string(index=False), '\n')
print(weekly.round(2).to_string(), '\n')
print(f'Weekly lift trend: {slope.slope:+.2f} pts/week, p={slope.pvalue:.3f}')
