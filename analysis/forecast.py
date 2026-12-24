"""Bonus: 4-week night demand forecast (weeks 9-12 after launch).

Why not a plain trend line? Total night orders fell over the first weeks, but that fall is
the free-delivery novelty wearing off, not demand dropping. The control group is flat.
So we forecast the two groups separately:
  * control: linear trend in weekly night orders (stable, no incentive)
  * free delivery: control level + an "excess" that decays exponentially (novelty)
and give 80% intervals from the residuals of the fit.
Writes outputs/forecast_weekly.csv and outputs/forecast_city.csv."""
import duckdb, numpy as np, pandas as pd

con = duckdb.connect('zippto.duckdb')
wk = con.execute("""
SELECT 1 + date_diff('day', DATE '2026-09-28', d.order_date) // 7 AS week, a.experiment_group AS grp, count(*) AS n
FROM delivered d JOIN read_csv('data/experiment_assignment.csv') a USING (customer_id)
WHERE d.since_launch AND d.is_night GROUP BY ALL ORDER BY 1""").fetchdf().pivot(index='week', columns='grp', values='n')
users = con.execute("SELECT experiment_group, count(*) FROM read_csv('data/experiment_assignment.csv') GROUP BY 1").fetchall()
users = dict(users)
scale = users['free_delivery'] / users['control']           # group size ratio

t = wk.index.to_numpy(float)
ctrl = wk['control'].to_numpy(float)
free = wk['free_delivery'].to_numpy(float)

# control: linear trend
b1, b0 = np.polyfit(t, ctrl, 1)
ctrl_fit = b0 + b1 * t
ctrl_sd = np.std(ctrl - ctrl_fit, ddof=2)

# free delivery: excess over the size-adjusted control level, decaying exponentially
excess = free - scale * ctrl_fit
pos = excess > 0
k, ln_a = np.polyfit(t[pos], np.log(excess[pos]), 1)        # log(excess) = ln_a + k*t
excess_fit = np.exp(ln_a + k * t)
free_sd = np.std(free - (scale * ctrl_fit + excess_fit), ddof=3)

fut = np.arange(9, 13, dtype=float)
ctrl_f = b0 + b1 * fut
keep_free = ctrl_f + scale * ctrl_f + np.exp(ln_a + k * fut)  # keep free delivery
end_free = ctrl_f + scale * ctrl_f                            # end free delivery: both groups behave like control
sd = np.sqrt(ctrl_sd**2 + free_sd**2)
z80 = 1.2816

fc = pd.DataFrame({'week_since_launch': fut.astype(int),
                   'forecast_keep_free_delivery': keep_free.round(0),
                   'forecast_end_free_delivery': end_free.round(0),
                   'low_80': (end_free - z80 * sd).round(0), 'high_80': (keep_free + z80 * sd).round(0)})
hist = pd.DataFrame({'week_since_launch': wk.index, 'actual': (ctrl + free).astype(int)})

# split by city using each city's share of night orders in the last 4 weeks
share = con.execute("""SELECT city, count(*) * 1.0 / sum(count(*)) OVER () AS share FROM delivered
WHERE since_launch AND is_night AND order_date >= DATE '2026-10-26' GROUP BY 1 ORDER BY 2 DESC""").fetchdf()
city = share.assign(**{f'week_{int(w)}': (share.share * v).round(0) for w, v in zip(fut, end_free)})

hist.merge(fc, how='outer').to_csv('outputs/forecast_weekly.csv', index=False)
city.to_csv('outputs/forecast_city.csv', index=False)
print(hist.merge(fc, how='outer').to_string(index=False))
print(f"\ncontrol trend {b1:+.1f} orders/week; novelty excess halves every {np.log(2)/-k:.1f} weeks")
print(city.round(3).to_string(index=False))
