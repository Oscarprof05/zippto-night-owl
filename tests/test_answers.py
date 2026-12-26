"""Checks that a fresh rebuild reproduces the submitted answers.

Run:  python build_all.py && python -m pytest -q
"""
import os
import sys

import duckdb
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from analysis.ask_data import answer  # noqa: E402


@pytest.fixture(scope="module")
def orders():
    return pd.read_parquet("dashboard_data/orders.parquet")


def near(a, b, tol=0.01):
    return abs(a - b) <= tol


def test_q1_delivered(orders):
    con = duckdb.connect("zippto.duckdb", read_only=True)
    assert con.execute("select count(*) from delivered").fetchone()[0] == 316_981


def test_q2_net_gmv_by_city(orders):
    d = orders[orders.since_launch]
    net = (d.groupby("city").gmv.sum() - d.groupby("city").refund_amount.sum()).round(2)
    assert list(net.sort_values(ascending=False).index) == ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    assert near(net["Bengaluru"], 32_123_771.74) and near(net["Hyderabad"], 16_815_852.52)


def test_q3_to_q9(orders):
    d = orders[orders.since_launch]
    n, day = d[d.is_night], d[~d.is_night]
    assert near(100 * d.is_night.mean(), 16.89)
    assert near(n.gmv.mean(), 475.08) and near(day.gmv.mean(), 575.30)
    assert near(100 * n.on_time.mean(), 80.31) and near(100 * day.on_time.mean(), 66.58)
    assert near(n.contribution_margin.mean(), -21.52) and near(day.contribution_margin.mean(), 97.17)
    assert n.groupby("city").contribution_margin.mean().idxmin() == "Hyderabad"
    assert near(100 * (n.groupby("customer_id").size() >= 2).mean(), 85.72)
    assert near(100 * n.refund_amount.sum() / n.gmv.sum(), 2.72)
    assert near(100 * day.refund_amount.sum() / day.gmv.sum(), 1.81)


def test_q10_q11_raw_counts():
    con = duckdb.connect("zippto.duckdb", read_only=True)
    raw = con.execute("select count(*) from read_csv_auto('data/orders.csv', all_varchar=true)").fetchone()[0]
    dedup = con.execute("select count(distinct order_id) from read_csv_auto('data/orders.csv', all_varchar=true)").fetchone()[0]
    utc = con.execute("select count(*) from read_csv_auto('data/orders.csv', all_varchar=true) "
                  "where created_at like '%Z'").fetchone()[0]
    assert raw - dedup == 3_702
    assert utc == 102_224


def test_q12_experiment():
    eff = pd.read_csv("dashboard_data/experiment_effects.csv")
    row = eff[eff.metric.str.contains("orders per assigned user", case=False)].iloc[0]
    assert near(row.free_delivery, 0.7467, 0.001) and near(row.control, 0.6501, 0.001)


@pytest.mark.parametrize("q,expect", [
    ("Which city has the worst night margin?", "Hyderabad"),
    ("night AOV vs day AOV", "₹475.08"),
    ("repeat rate at night", "85.72%"),
    ("night margin before launch", "no night orders before launch"),
])
def test_ask_the_data(orders, q, expect):
    assert expect in answer(q, orders)[0]
