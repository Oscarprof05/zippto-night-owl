"""Bonus: "ask the data" for the dashboard.

Turns a plain-English question into filters + a metric + an optional breakdown, then
computes the answer directly from the cleaned orders table. No language model is involved,
so it cannot make up a number: every answer comes with the exact filters used, and anything
it does not understand gets a "try one of these" reply instead of a guess.
"""
import re

import pandas as pd

CITIES = {
    "Bengaluru": ["bengaluru", "bangalore", "blr"],
    "Mumbai": ["mumbai", "bombay"],
    "Gurugram": ["gurugram", "gurgaon"],
    "Hyderabad": ["hyderabad", "hyd"],
}
BANDS = {
    "Night (00-04)": ["night", "late-night", "late night", "midnight"],
    "Morning (06-12)": ["morning"],
    "Afternoon (12-17)": ["afternoon"],
    "Evening (17-22)": ["evening"],
    "Late evening (22-24)": ["late evening"],
}
# metric key -> (label, keywords, function(df) -> value, format)
METRICS = {
    "margin": ("Contribution margin per order", ["margin", "profit", "making money", "losing money", "loss", "lose", "loses", "losing",
                                                 "unit economics"],
               lambda d: d.contribution_margin.mean(), "₹{:,.2f}"),
    "aov": ("Average order value", ["aov", "average order", "basket", "order value"],
            lambda d: d.gmv.mean(), "₹{:,.2f}"),
    "net_gmv": ("Net GMV (after refunds)", ["net gmv", "net revenue after refund"],
                lambda d: d.gmv.sum() - d.refund_amount.sum(), "₹{:,.2f}"),
    "gmv": ("GMV", ["gmv", "sales", "revenue"], lambda d: d.gmv.sum(), "₹{:,.2f}"),
    "on_time": ("On-time delivery rate", ["on-time", "on time", "late deliver", "delivery time"],
                lambda d: 100 * d.on_time.mean(), "{:.2f}%"),
    "refund": ("Refund rate (refunded GMV ÷ GMV)", ["refund"],
               lambda d: 100 * d.refund_amount.sum() / d.gmv.sum(), "{:.2f}%"),
    "repeat": ("Repeat rate (customers with 2+ orders)", ["repeat", "come back", "loyal"],
               lambda d: 100 * (d.groupby("customer_id").size() >= 2).mean(), "{:.2f}%"),
    "share": ("Night share of orders", ["share", "what percent", "what %", "proportion"],
              lambda d: 100 * d.is_night.mean(), "{:.2f}%"),
    "orders": ("Delivered orders", ["how many", "orders", "count", "volume", "number of"],
               lambda d: len(d), "{:,.0f}"),
}
BREAKDOWNS = {
    "city": ["by city", "per city", "each city", "which city", "cities"],
    "hour_band": ["by band", "by hour band", "per band", "each band", "which band", "time of day"],
    "hour": ["by hour", "per hour", "each hour", "which hour"],
    "week_start": ["by week", "per week", "weekly", "each week", "trend", "over time"],
    "store_id": ["by store", "per store", "each store", "which store", "stores"],
    "experiment_group": ["by group", "free delivery vs", "vs control", "experiment", "free vs"],
}
EXAMPLES = [
    "Which city has the worst night margin?",
    "What is the night AOV vs day AOV?",
    "On-time rate by hour band",
    "Night orders per week in Hyderabad",
    "Refund rate at night by city",
    "Which store in Gurugram loses the most at night?",
    "Night margin by experiment group",
]


def _fmt(fmt, v):
    """Indian-style minus: -₹52.14 rather than ₹-52.14."""
    return "−" + fmt.format(-v) if v < 0 else fmt.format(v)


def _has(q, words):
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", q) for w in words)


def parse(question):
    q = question.lower().strip()
    spec = {"cities": [], "bands": [], "group": None, "period": "since", "metric": None,
            "by": None, "compare_day_night": False, "worst": None}
    for city, words in CITIES.items():
        if _has(q, words):
            spec["cities"].append(city)
    # "late evening" must win over "evening"; "night" alone means the 00-04 band
    if _has(q, ["late evening"]):
        spec["bands"].append("Late evening (22-24)")
    for band, words in BANDS.items():
        if band == "Late evening (22-24)":
            continue
        if band == "Evening (17-22)" and _has(q, ["late evening"]):
            continue
        if _has(q, words):
            spec["bands"].append(band)
    if _has(q, ["day", "daytime", "day orders"]) and "Night (00-04)" in spec["bands"]:
        spec["compare_day_night"] = True
        spec["bands"].remove("Night (00-04)")
    elif _has(q, ["day", "daytime"]) and not spec["bands"]:
        spec["bands"] = [b for b in BANDS if b != "Night (00-04)"]
    if _has(q, ["free delivery", "free-delivery", "treatment"]) and not _has(q, ["vs", "versus", "by group"]):
        spec["group"] = "free_delivery"
    elif _has(q, ["control"]) and not _has(q, ["vs", "versus", "by group"]):
        spec["group"] = "control"
    if _has(q, ["before launch", "pre-launch", "prelaunch", "before night"]):
        spec["period"] = "before"
    elif _has(q, ["all 16 weeks", "all weeks", "whole period", "overall period", "16 weeks"]):
        spec["period"] = "all"
    for key, (_, words, _, _) in METRICS.items():
        if _has(q, words):
            spec["metric"] = key
            break
    for col, words in BREAKDOWNS.items():
        if _has(q, words):
            spec["by"] = col
            break
    if _has(q, ["worst", "most negative", "lowest", "least", "loses the most", "lose the most", "weakest"]):
        spec["worst"] = True
    elif _has(q, ["best", "highest", "most", "top", "strongest"]):
        spec["worst"] = False
    return spec


def answer(question, orders):
    """Returns (text, table or None). Text always states the filters used."""
    spec = parse(question)
    if spec["metric"] is None:
        if spec["by"] or spec["cities"] or spec["bands"]:
            spec["metric"] = "orders"
        else:
            return ("I could not tell which number you want. I understand orders, GMV, net GMV, AOV, "
                    "margin, on-time, refund rate, repeat rate and night share, filtered by city, hour band, "
                    "experiment group and period. Try one of the examples.", None)
    label, _, fn, fmt = METRICS[spec["metric"]]

    d = orders
    period_txt = {"since": "since launch (28 Sep)", "before": "8 weeks before launch",
                  "all": "all 16 weeks"}[spec["period"]]
    if spec["period"] == "since":
        d = d[d.since_launch]
    elif spec["period"] == "before":
        d = d[~d.since_launch]
    if spec["cities"]:
        d = d[d.city.isin(spec["cities"])]
    if spec["group"]:
        d = d[d.experiment_group == spec["group"]]

    filters = [period_txt]
    if spec["cities"]:
        filters.append("city = " + ", ".join(spec["cities"]))
    if spec["group"]:
        filters.append("group = " + spec["group"])

    if spec["compare_day_night"]:
        d2 = d.assign(band=d.is_night.map({True: "Night (00-04)", False: "Day (all other hours)"}))
        if spec["by"]:
            t = d2.groupby([spec["by"], "band"]).apply(fn, include_groups=False).unstack("band")
        else:
            t = d2.groupby("band").apply(fn, include_groups=False).to_frame(label)
        txt = f"**{label}, night vs day** ({'; '.join(filters)})."
        if not spec["by"]:
            txt += " " + " · ".join(f"{k}: **{_fmt(fmt, v)}**" for k, v in t[label].items())
        return txt, t.round(2)

    if spec["bands"] and spec["metric"] != "share":   # night share needs day orders in the denominator
        d = d[d.hour_band.isin(spec["bands"])]
        filters.append("hour band = " + ", ".join(spec["bands"]))
    if d.empty and spec["period"] == "before" and "Night (00-04)" in spec["bands"]:
        return ("Night delivery launched on 28 Sep, so there are no night orders before launch. "
                "Ask about day orders before launch, or night orders since launch.", None)
    if d.empty:
        return f"No delivered orders match ({'; '.join(filters)}).", None

    if spec["by"]:
        t = d.groupby(spec["by"]).apply(fn, include_groups=False).rename(label)
        t = t.to_frame()
        if spec["by"] == "week_start":
            t.index = pd.to_datetime(t.index).strftime("%d %b")
        if spec["worst"] is not None:
            t = t.sort_values(label, ascending=spec["worst"])
            top_name, top_val = t.index[0], t[label].iloc[0]
            word = "lowest" if spec["worst"] else "highest"
            txt = (f"**{top_name}** has the {word} {label.lower()}: **{_fmt(fmt, top_val)}** "
                   f"({'; '.join(filters)}).")
        else:
            txt = f"**{label} by {spec['by'].replace('_', ' ')}** ({'; '.join(filters)})."
        return txt, t.round(2)

    val = fn(d)
    return (f"{label}: **{_fmt(fmt, val)}** ({'; '.join(filters)}; {len(d):,} delivered orders).", None)
