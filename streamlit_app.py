"""Zippto Night Owl dashboard (M5).

Reads dashboard_data/, produced by the same SQL used for the answer table, so every
number here matches the report. Run locally:  streamlit run streamlit_app.py
"""
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analysis.ask_data import EXAMPLES, answer

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

BAND_ORDER = ["Night (00-04)", "Morning (06-12)", "Afternoon (12-17)",
              "Evening (17-22)", "Late evening (22-24)"]
NIGHT, DAY = "#3B4CCA", "#F2A541"


@st.cache_resource(show_spinner="First load: downloading the dataset and rebuilding all tables (about a minute)...")
def build():
    """On a fresh deploy dashboard_data/ does not exist yet, so run the full pipeline once."""
    needed = ["orders.parquet", "experiment_effects.csv", "m2_night_breakeven.csv", "forecast_weekly.csv"]
    if not all(os.path.exists(os.path.join("dashboard_data", f)) for f in needed):
        import build_all
        build_all.main()
    return True


@st.cache_data
def load():
    o = pd.read_parquet("dashboard_data/orders.parquet")
    o["week_start"] = pd.to_datetime(o["week_start"])
    o["band"] = o["is_night"].map({True: "Night", False: "Day"})
    eff = pd.read_csv("dashboard_data/experiment_effects.csv")
    rnd = pd.read_csv("dashboard_data/experiment_randomisation.csv")
    wk = pd.read_csv("dashboard_data/experiment_weekly.csv")
    be = pd.read_csv("dashboard_data/m2_night_breakeven.csv")
    fw = pd.read_csv("dashboard_data/forecast_weekly.csv")
    fcity = pd.read_csv("dashboard_data/forecast_city.csv")
    return o, eff, rnd, wk, be, fw, fcity


build()
orders, effects, randomisation, weekly_exp, breakeven, forecast_wk, forecast_city = load()

# ------------------------------------------------------------------ filters
st.sidebar.title("🌙 Filters")
period = st.sidebar.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"], index=0)
cities = st.sidebar.multiselect("City", sorted(orders.city.unique()), default=sorted(orders.city.unique()))
bands = st.sidebar.multiselect("Hour band", BAND_ORDER, default=BAND_ORDER)
groups = st.sidebar.multiselect("Experiment group", ["free_delivery", "control"],
                                default=["free_delivery", "control"])
weeks = sorted(orders.week_start.unique())
if period.startswith("Since"):
    weeks = [w for w in weeks if w >= pd.Timestamp("2026-09-28")]
w_from, w_to = st.sidebar.select_slider(
    "Week (starting Monday)", options=weeks, value=(weeks[0], weeks[-1]),
    format_func=lambda d: pd.Timestamp(d).strftime("%d %b"))

f = orders[
    orders.city.isin(cities) & orders.hour_band.isin(bands)
    & orders.experiment_group.isin(groups)
    & orders.week_start.between(w_from, w_to)
]
if period.startswith("Since"):
    f = f[f.since_launch]

st.sidebar.caption(f"{len(f):,} delivered orders in view")
st.sidebar.markdown("---")
st.sidebar.caption("Night = 00:00–03:59 IST. Margin = 22% × (GMV − discount) + delivery fee "
                   "− rider − packaging − night store cost (₹2,300 per night-enabled store per night, "
                   "spread over that store-night's orders).")

st.title("Zippto Night Owl: are late-night orders making or losing money?")
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()


def kpis(df):
    cust = df.groupby("customer_id").size()
    return {
        "Orders": f"{len(df):,}",
        "GMV": f"₹{df.gmv.sum() / 1e5:,.1f} L",
        "Net GMV": f"₹{(df.gmv.sum() - df.refund_amount.sum()) / 1e5:,.1f} L",
        "AOV": f"₹{df.gmv.mean():,.0f}",
        "Margin / order": f"₹{df.contribution_margin.mean():,.2f}",
        "Repeat rate": f"{100 * (cust >= 2).mean():.1f}%",
        "On-time": f"{100 * df.on_time.mean():.1f}%",
    }


for col, (k, v) in zip(st.columns(7), kpis(f).items()):
    col.metric(k, v)

tab1, tab2, tab3, tab6, tab7, tab4, tab5 = st.tabs(
    ["📊 Overview", "💰 Night unit economics", "🧪 Experiment", "🔮 Forecast", "💬 Ask the data",
     "🔎 Drill-down", "🧹 Data quality"])

# ------------------------------------------------------------------ overview
with tab1:
    c1, c2 = st.columns(2)
    wk = f.groupby(["week_start", "band"]).size().reset_index(name="orders")
    c1.plotly_chart(px.bar(wk, x="week_start", y="orders", color="band", barmode="stack",
                           color_discrete_map={"Night": NIGHT, "Day": DAY},
                           title="Delivered orders per week"), width="stretch")
    bm = (f.groupby("hour_band").contribution_margin.mean().reindex(BAND_ORDER).dropna()
          .reset_index(name="margin"))
    fig = px.bar(bm, x="hour_band", y="margin", title="Contribution margin per order by hour band (₹)",
                 color=bm.margin > 0, color_discrete_map={True: "#2E9E5B", False: "#D64545"})
    fig.update_layout(showlegend=False)
    c2.plotly_chart(fig, width="stretch")

    st.subheader("Night vs day")
    nd = f.groupby("band").agg(
        orders=("order_id", "size"), aov=("gmv", "mean"), margin_per_order=("contribution_margin", "mean"),
        on_time_pct=("on_time", lambda s: 100 * s.mean()),
        refund_rate_pct=("refund_amount", "sum"), gmv=("gmv", "sum"))
    nd["refund_rate_pct"] = 100 * nd.refund_rate_pct / nd.gmv
    st.dataframe(nd.drop(columns="gmv").round(2), width="stretch")

    st.subheader("Margin per order: city × hour band (₹)")
    piv = f.pivot_table(index="city", columns="hour_band", values="contribution_margin", aggfunc="mean")
    piv = piv[[b for b in BAND_ORDER if b in piv.columns]]
    st.plotly_chart(px.imshow(piv.round(1), text_auto=True, color_continuous_scale="RdYlGn",
                              color_continuous_midpoint=0, aspect="auto"), width="stretch")

# ------------------------------------------------------------------ night economics
with tab2:
    n = f[f.is_night]
    if n.empty:
        st.info("Select the Night hour band to see night economics.")
    else:
        st.subheader("Where the money goes on an average night order")
        steps = [("Net revenue", n.net_revenue.mean()), ("Rider", -n.rider_cost.mean()),
                 ("Packaging", -n.packaging_cost.mean()), ("Night store cost", -n.store_cost_alloc.mean())]
        fig = go.Figure(go.Waterfall(
            x=[s[0] for s in steps] + ["Contribution margin"],
            measure=["absolute", "relative", "relative", "relative", "total"],
            y=[s[1] for s in steps] + [0], text=[f"₹{s[1]:,.2f}" for s in steps] + [""],
            decreasing={"marker": {"color": "#D64545"}}, increasing={"marker": {"color": "#2E9E5B"}},
            totals={"marker": {"color": NIGHT}}))
        fig.update_layout(height=380)
        st.plotly_chart(fig, width="stretch")
        st.subheader("Break-even: orders needed per night-enabled store per night")
        st.caption("Each night-enabled store costs ₹2,300 a night. Break-even = 2,300 ÷ margin per order before "
                   "store cost. Full period since launch, all users (not affected by filters).")
        st.dataframe(breakeven, width="stretch", hide_index=True)
        hr = n.groupby(["hour", "city"]).size().reset_index(name="orders")
        st.plotly_chart(px.line(hr, x="hour", y="orders", color="city", markers=True,
                                title="Night orders by hour"), width="stretch")

# ------------------------------------------------------------------ experiment
with tab3:
    st.subheader("Free night delivery vs control (customers randomised 50/50 on 28 Sep)")
    st.caption("All metrics per assigned user over the 8 weeks since launch, 95% bootstrap CIs "
               "(2,000 resamples of users). Full experiment population, not affected by filters.")
    show = effects.copy()
    for c in ["free_delivery", "control", "abs_diff", "diff_ci_low", "diff_ci_high",
              "lift_pct", "lift_ci_low", "lift_ci_high"]:
        show[c] = show[c].round(2)
    show["p_value"] = show.p_value.map(lambda p: "<0.001" if p <= 0.001 else f"{p:.3f}")
    st.dataframe(show, width="stretch", hide_index=True)

    fig = go.Figure()
    fig.add_bar(x=weekly_exp.week_since_launch, y=weekly_exp.lift_pct, marker_color=NIGHT,
                text=weekly_exp.lift_pct.round(1).astype(str) + "%", name="Lift")
    fig.add_hline(y=0, line_color="grey")
    fig.update_layout(title="Novelty check: lift in night orders per user, week by week",
                      xaxis_title="Week since launch", yaxis_title="Lift vs control (%)")
    st.plotly_chart(fig, width="stretch")
    st.caption("Randomisation checks")
    st.dataframe(randomisation.round(4), width="stretch", hide_index=True)

# ------------------------------------------------------------------ forecast (bonus)
with tab6:
    st.subheader("Night orders: next 4 weeks (weeks 9-12 after launch)")
    st.caption("Control group = linear trend; free-delivery group = control level + a novelty excess that decays "
               "exponentially (it halves about every 2 weeks). Shaded band = 80% interval. Full population, "
               "not affected by filters.")
    fig = go.Figure()
    fig.add_scatter(x=forecast_wk.week_since_launch, y=forecast_wk.actual, mode="lines+markers",
                    name="Actual", line_color=NIGHT)
    fut = forecast_wk.dropna(subset=["forecast_end_free_delivery"])
    fig.add_scatter(x=list(fut.week_since_launch) + list(fut.week_since_launch[::-1]),
                    y=list(fut.high_80) + list(fut.low_80[::-1]), fill="toself", mode="none",
                    fillcolor="rgba(59,76,202,0.15)", name="80% interval")
    fig.add_scatter(x=fut.week_since_launch, y=fut.forecast_keep_free_delivery, mode="lines+markers",
                    name="Forecast: keep free delivery", line=dict(dash="dash", color=DAY))
    fig.add_scatter(x=fut.week_since_launch, y=fut.forecast_end_free_delivery, mode="lines+markers",
                    name="Forecast: end free delivery", line=dict(dash="dot", color="#2E9E5B"))
    fig.update_layout(xaxis_title="Week since launch", yaxis_title="Night orders per week")
    st.plotly_chart(fig, width="stretch")
    st.markdown("**By city (if free delivery ends)**")
    st.dataframe(forecast_city.drop(columns="share"), width="stretch", hide_index=True)

# ------------------------------------------------------------------ ask the data (bonus)
with tab7:
    st.subheader("Ask the data in plain English")
    st.caption("Answers are computed directly from the cleaned orders (no language model, so no made-up "
               "numbers). Each answer lists the exact filters it used. Sidebar filters do not apply here; "
               "put the city, hour band or group in your question.")
    pick = st.selectbox("Try an example", ["(type your own below)"] + EXAMPLES)
    q = st.text_input("Your question", value="" if pick.startswith("(") else pick,
                      placeholder="e.g. Which city has the worst night margin?")
    if q:
        text, table = answer(q, orders)
        st.markdown(text)
        if table is not None:
            st.dataframe(table, width="stretch")

# ------------------------------------------------------------------ drill-down
with tab4:
    city = st.selectbox("City", sorted(f.city.unique()))
    fc = f[f.city == city]
    store = fc.groupby("store_id").agg(
        orders=("order_id", "size"), night_orders=("is_night", "sum"), aov=("gmv", "mean"),
        margin_per_order=("contribution_margin", "mean"), on_time_pct=("on_time", lambda s: 100 * s.mean())
    ).round(2).sort_values("margin_per_order")
    st.subheader(f"{city}: stores")
    st.dataframe(store, width="stretch")
    pick = st.selectbox("Store", store.index)
    fs = fc[fc.store_id == pick]
    daily = fs.groupby(["order_date", "band"]).agg(orders=("order_id", "size"),
                                                   margin=("contribution_margin", "sum")).reset_index()
    st.plotly_chart(px.line(daily, x="order_date", y="orders", color="band",
                            color_discrete_map={"Night": NIGHT, "Day": DAY},
                            title=f"{pick}: orders per day"), width="stretch")
    st.plotly_chart(px.bar(fs.groupby("hour").contribution_margin.mean().reset_index(),
                           x="hour", y="contribution_margin",
                           title=f"{pick}: margin per order by hour (₹)"), width="stretch")

# ------------------------------------------------------------------ data quality
with tab5:
    st.subheader("Issues found in the raw data and how they were fixed")
    st.table(pd.DataFrame([
        ["Mixed timezones (legacy_pos stamps UTC)", "102,224 raw rows", "+5h30m to UTC rows"],
        ["City spellings (Bombay, BLR, Gurgaon, Hyd, trailing spaces…)", "102,359 raw rows", "Mapped to 4 cities"],
        ["Duplicate orders (exact copies + logged by both systems)", "3,702 rows", "Kept one per order_id"],
        ["Test orders (C_TEST_QA, ₹1)", "917 raw / 900 after dedup", "Removed"],
        ["Refunds as negative rows (id ends -R)", "10,005 rows", "Linked to parent order"],
        ["Cancelled orders", "8,661 rows", "Excluded from delivered metrics"],
    ], columns=["Issue", "Rows affected", "Fix"]))
    st.caption("340,249 raw rows → 336,547 after dedup → 335,647 after removing tests → 316,981 delivered orders.")
