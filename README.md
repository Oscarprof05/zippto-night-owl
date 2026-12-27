# Zippto Night Owl: are late-night orders making or losing money?

India AI Open, Round 2, Data Analyst (Gen AI), Build track.

**Live dashboard:** https://zippto-night-owl-vishvash.streamlit.app · **Report (CFO memo, M1–M7, bonus):** [docs/report.md](docs/report.md)

## How to run
```bash
pip install -r requirements.txt
python build_all.py          # downloads the official dataset into data/, rebuilds everything, prints the 12 answers
streamlit run streamlit_app.py
python -m pytest -q          # 9 checks: a fresh rebuild reproduces all 12 answers + ask-the-data
```
The dataset is not committed. `build_all.py` downloads it from the AccioJob link in the brief.
- `sql/01_clean.sql`: data cleaning (city names, UTC→IST, duplicates, test orders, refunds)
- `sql/02_answers.sql`: unit economics and the 12 business questions
- `docs/answer_table.md`: answers with notes

## M1 Data quality: issues found and fixes

| Issue | Rows affected | Fix |
|---|---|---|
| Mixed timezones: `legacy_pos` stamps UTC (`...Z`), `app` stamps IST | 102,224 raw rows | +5h30m to UTC rows. Without it, ~5h30m shifts orders in and out of the 00:00–04:00 night window. Check: night share is 16.88% (app) vs 16.91% (legacy) after the fix. |
| City spellings (Bombay, mumbai, BLR, Bangalore, Gurgaon, Hyd, trailing spaces…) | 102,359 raw rows in 9 variants | Trim, lower-case, map to 4 cities |
| Duplicate orders | 3,702 rows | Same order_id twice: 1,133 exact copies + 2,569 logged by both systems. Identical after city and time fixes, so keep 1 per order_id |
| Test orders (`is_test`, customer `C_TEST_QA`, ₹1 GMV) | 917 raw → 900 after dedup | Removed |
| Refunds as negative rows (`status = REFUNDED`, id `<order>-R`) | 10,005 | Excluded from order counts; linked to parent order for net GMV and refund rate |
| Cancelled orders | 8,661 | Excluded (metrics use delivered only) |

Counts: 340,249 raw rows → 336,547 after dedup → 335,647 after removing tests → **316,981 delivered orders**.

## Pipeline steps (all run by build_all.py)
```bash
python run_answers.py                     # clean + 12 answers           (sql/01, sql/02)
python analysis/experiment.py             # M4 experiment readout        -> outputs/
python analysis/bonus_night_users_day.py  # bonus: do night users order more by day?
python analysis/export_dashboard_data.py  # M2 tables (sql/03) + dashboard data
streamlit run streamlit_app.py            # M5 dashboard
```

## Repo map
| Path | What |
|---|---|
| `sql/01_clean.sql` | M1 cleaning |
| `sql/02_answers.sql` | M3 the 12 questions (+ costed orders) |
| `sql/03_unit_economics.sql` | M2 margin by hour band, city, break-even |
| `analysis/experiment.py` | M4 randomisation checks, effects with bootstrap CIs, novelty |
| `analysis/bonus_night_users_day.py` | Bonus: day halo of night users (difference-in-differences) |
| `analysis/forecast.py` | Bonus: 4-week night demand forecast (control trend + decaying novelty) |
| `analysis/ask_data.py` | Bonus: "ask the data" tab: plain-English question → filters + metric, computed from the cleaned orders |
| `tests/test_answers.py` | Checks that a rebuild reproduces the submitted answers |
| `build_all.py` | Downloads the data and runs every step |
| `streamlit_app.py` | M5 dashboard (runs build_all.py on first load) |
| `docs/report.md` | Report: CFO memo (M6), M1–M4, bonus, M7 |
