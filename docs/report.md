# Zippto Night Owl: are late-night orders making or losing money?

**India AI Open · Round 2 · Data Analyst (Gen AI) · Build**
Repo: https://github.com/Oscarprof05/zippto-night-owl · Dashboard: https://zippto-night-owl-vishvash.streamlit.app

---

## CFO memo (1 page)

**To:** CFO and Head of Growth · **Re:** Night delivery (00:00–04:00), 8 weeks after launch

**Decision: keep night delivery, but restructure it. Do not roll out free night delivery.**

1. **Keep nights in Bengaluru and Mumbai.** They are close to break-even (−₹1.77 and −₹9.41 per night order).
2. **Cut Hyderabad and Gurugram from 4 night stores to 2 each.** Both lose about ₹51–52 per night order because each night store gets only about 23 orders, against a break-even of about 47.
3. **End blanket free night delivery.** Its lift faded to zero by week 8 and it lowers margin.

**Evidence**

1. **Nights lose money, days do not.** Since launch, a night order earns ₹113.71 net revenue, but costs ₹58 rider + ₹7 packaging + ₹70.23 night store cost. That leaves **−₹21.52 per night order**, against **+₹97.17 per day order**. Over 8 weeks nights lost **₹6.3 lakh**, against ₹1.40 crore earned by day orders. The loss is entirely the fixed store cost: before store cost, a night order makes ₹48.71.
2. **The problem is density, not demand.** A night-enabled store needs **about 47 orders a night** to cover its ₹2,300 cost. Bengaluru gets 45 and Mumbai 40, while Hyderabad (22.6) and Gurugram (23.4) are at half that. Halving their night stores would roughly double orders per store and bring them close to break-even, if delivery times hold.
3. **The habit is real, but free delivery only buys a short spike.** 85.7% of night customers ordered at night 2 or more times. Free delivery raised night orders per assigned user by **+14.9%** (95% CI +9.9% to +20.0%), but the lift fell from +37% in week 1 to **0% in week 8** (a novelty effect). It did not get more users to try nights (conversion +0.35 pts, not significant). It also cut margin per night order by ₹24.73, so **total margin per user fell 2.0%**.

**Risks**

- Fewer night stores in Hyderabad and Gurugram means longer distances. On-time at night (80.3%) could drop and refunds (already 2.72% at night vs 1.81% by day) could rise. Pilot the change for 4 weeks in one city first.
- Night users do not order more during the day (difference-in-differences: −0.007 day orders per week). So nights must pay for themselves, with no day halo to count on.
- Eight weeks is short. The novelty decline may continue, and holiday and festive demand is not yet in the data.

**Forecast (bonus).** Expect about **3,500–3,560 night orders a week** over the next 4 weeks. Ending free delivery costs only about **20–40 night orders a week** (about 1%). It raises night margin by about **₹42,000–44,000 a week** (≈₹1.7 lakh over 4 weeks), because the free-delivery group goes back to paying the ₹25 fee.

---

## M1 Data quality

| Issue | Rows affected | Fix |
|---|---|---|
| **UTC and IST mixed.** `legacy_pos` stamps UTC (`…Z`), `app` stamps IST. This matters most for a midnight window, because an unconverted 23:30 UTC order is really 05:00 IST. | **102,224** raw rows | +5h30m added to UTC rows. Check: after the fix, the night share is 16.88% (app) vs 16.91% (legacy). |
| **City spellings:** Bombay, mumbai, BLR, Bangalore, bengaluru␣, Gurgaon, gurugram, Hyd, hyderabad␣ | **102,359** raw rows (9 variants) | Trim + lower-case + map to Bengaluru, Mumbai, Gurugram, Hyderabad |
| **Duplicate orders** | **3,702** rows | 1,133 exact copies + 2,569 orders logged by both systems (same order, UTC vs IST and/or a different city spelling). Identical after the two fixes above, so I kept one row per `order_id`. |
| **Test orders** (`is_test`, customer `C_TEST_QA`, id `T…`, ₹1 GMV) | 917 raw / **900** after dedup | Removed |
| **Refunds as negative rows** (`status = REFUNDED`, id `<order>-R`) | **10,005** | Kept out of order counts. Linked to the parent order, so each refund takes the parent's city, night/day band and period, not the refund's own (later) timestamp. |
| Cancelled orders | 8,661 | Excluded (all metrics use delivered orders) |

**Counts before → after:** 340,249 raw rows → 336,547 after dedup → 335,647 after removing tests → **316,981 delivered orders** (+10,005 refund rows, +8,661 cancelled).

---

## M2 Unit economics (since launch)

**Margin build per order:** GMV → net revenue = 22% × (GMV − discount) + delivery fee → minus rider cost (₹58 at 00–04, ₹42 at 22–24, ₹34 otherwise) → minus packaging ₹7 → minus night store cost. The night store cost is ₹2,300 for every night-enabled store on every night since launch: 16 stores × 56 nights = **₹20,60,800**, including store-nights with no orders, spread over that store-night's orders.

| Hour band | Orders | AOV | Net revenue | Rider | Packaging | Store cost | **Margin/order** | Margin total |
|---|---|---|---|---|---|---|---|---|
| Night (00–04) | 29,343 | ₹475.08 | ₹113.71 | ₹58 | ₹7 | ₹70.23 | **−₹21.52** | −₹6,31,513 |
| Morning (06–12) | 30,545 | ₹573.51 | ₹138.61 | ₹34 | ₹7 | – | **₹97.61** | ₹29,81,613 |
| Afternoon (12–17) | 39,435 | ₹579.37 | ₹139.88 | ₹34 | ₹7 | – | **₹98.88** | ₹38,99,385 |
| Evening (17–22) | 59,747 | ₹573.48 | ₹138.58 | ₹34 | ₹7 | – | **₹97.58** | ₹58,29,943 |
| Late evening (22–24) | 14,656 | ₹575.48 | ₹139.02 | ₹42 | ₹7 | – | **₹90.02** | ₹13,19,373 |

**Margin per order by city × band (₹)**

| City | Night | Morning | Afternoon | Evening | Late evening |
|---|---|---|---|---|---|
| Bengaluru | **−1.77** | 97.70 | 99.50 | 96.97 | 88.85 |
| Mumbai | **−9.41** | 97.62 | 98.39 | 97.74 | 90.41 |
| Gurugram | **−50.65** | 98.12 | 99.33 | 98.04 | 90.26 |
| Hyderabad | **−52.14** | 96.94 | 98.11 | 97.99 | 91.37 |

**Night break-even**

| City | Night orders | Store-nights | Orders per store-night | Margin before store cost | Break-even orders per store-night | Margin after store cost |
|---|---|---|---|---|---|---|
| Bengaluru | 10,070 | 224 | 45.0 | ₹49.39 | 46.6 | −₹1.77 |
| Mumbai | 8,973 | 224 | 40.1 | ₹48.01 | 47.9 | −₹9.41 |
| Gurugram | 5,239 | 224 | 23.4 | ₹47.68 | 48.2 | −₹50.65 |
| Hyderabad | 5,061 | 224 | 22.6 | ₹49.65 | 46.3 | −₹52.14 |
| **All** | 29,343 | 896 | 32.7 | ₹48.71 | 47.2 | **−₹21.52** |

**Are night orders margin-positive? No.** They earn ₹48.71 before the fixed night store cost, and ₹70.23 of store cost per order turns that into −₹21.52. Their AOV is also 17% lower (₹475 vs ₹575).

---

## M3 The 12 questions

| # | Question | Answer | Query |
|---|---|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** | `sql/02_answers.sql` Q1 |
| 2 | Net GMV by city since launch, ranked | 1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52 | Q2 |
| 3 | Night share of orders since launch | **16.89%** (29,343 / 173,726) | Q3 |
| 4 | AOV since launch | Night **₹475.08** · Day **₹575.30** | Q4 |
| 5 | On-time % since launch | Night **80.31%** · Day **66.58%** | Q5 |
| 6 | Contribution margin per order since launch | Night **−₹21.52** · Day **₹97.17** | Q6 |
| 7 | Most negative CM per night order | **Hyderabad, −₹52.14** | Q7 |
| 8 | Night repeat rate | **85.72%** (of 8,968 night customers) | Q8 |
| 9 | Refund rate since launch | Night **2.72%** · Day **1.81%** | Q9 |
| 10 | Duplicate order rows removed | **3,702** | Q10 |
| 11 | Raw rows stamped in UTC | **102,224** | Q11 |
| 12 | Night orders per assigned user | Free delivery **0.7467** · Control **0.6501** · Lift **+14.85%** | Q12 |

Notes: Q10 is 3,685 if test orders are removed before de-duplicating (17 test rows were duplicates). Q6 follows the cost-sheet formula, which does not subtract refunds.

---

## M4 Experiment readout: free night delivery vs control

**Design.** On 28 Sep, all 42,000 customers were randomised: 21,098 to free night delivery (₹0 fee instead of ₹25) and 20,902 to control. The analysis is per assigned user, over the 8 weeks since launch, with 95% confidence intervals from a bootstrap over users (2,000 resamples).

**Randomisation check: passed.**

| Check | Free delivery | Control | p-value |
|---|---|---|---|
| Users assigned (sample-ratio mismatch) | 21,098 | 20,902 | 0.34 |
| Home-city mix | – | – | 0.49 |
| Orders per user, 8 weeks before launch | 3.408 | 3.414 | 0.83 |
| GMV per user, 8 weeks before launch | ₹1,961.78 | ₹1,972.91 | 0.53 |
| Signup date | – | – | 0.009 |

The signup-date difference is about 3 days on an average tenure of about 8–9 months. It is statistically detectable with 42,000 users but practically negligible, and pre-launch ordering, the behaviour that matters, is balanced.

**Effects**

| Metric | Free delivery | Control | Difference (95% CI) | Lift (95% CI) | p |
|---|---|---|---|---|---|
| Conversion: % users with 1+ night order | 21.53% | 21.18% | +0.35 pts (−0.43 to +1.11) | +1.7% (−2.0% to +5.3%) | 0.39 |
| **Frequency: night orders per assigned user** | 0.747 | 0.650 | +0.097 (+0.065 to +0.128) | **+14.9% (+9.9% to +20.0%)** | <0.001 |
| Night orders per night customer | 3.47 | 3.07 | +0.40 (+0.33 to +0.47) | +13.0% (+10.6% to +15.3%) | <0.001 |
| Night AOV | ₹475.54 | ₹474.54 | +₹0.99 (−₹4.44 to +₹6.37) | +0.2% | 0.73 |
| Night margin per night order (before store cost) | ₹37.26 | ₹61.99 | −₹24.73 (−₹25.92 to −₹23.61) | −39.9% | <0.001 |
| Night margin per assigned user (before store cost) | ₹27.82 | ₹40.30 | −₹12.48 | −31.0% | <0.001 |
| Day orders per assigned user (cannibalisation) | 3.454 | 3.421 | +0.033 (−0.022 to +0.092) | +1.0% | 0.27 |
| **Total margin per assigned user (day + night)** | ₹364.37 | ₹371.84 | **−₹7.47 (−₹13.56 to −₹1.50)** | **−2.0%** | 0.016 |

**Novelty check: the effect fades.**

| Week since launch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Lift in night orders per user | +36.6% | +27.2% | +12.0% | +14.4% | +10.2% | +12.5% | +7.5% | **0.0%** |

The lift declines by about 4.3 percentage points per week (p = 0.002).

**Reading.** Free delivery made existing night users order more often at first, but it did not bring new users to nights, it did not change basket size, and the extra orders did not cover the ₹25 fee given away. Free delivery lowered total margin per user.

**Could this be wrong?**

- The 8-week average (+14.9%) overstates the long-run effect, because the week-8 lift is about 0. More weeks are needed to see whether it settles above zero.
- Weekly lifts are noisier than the overall figure (about 1,700–2,300 orders per arm per week).
- The margin comparison leaves out the fixed night store cost, because store cost does not change with the experiment. Free delivery is therefore not judged on the store-cost problem, only on the incremental margin it creates.
- Only 1 of 5 balance checks failed (signup date), and its size is trivial.

---

## Bonus: do night users order more during the day too?

| Segment | Customers | Day orders/week before launch | Day orders/week after | Change |
|---|---|---|---|---|
| Night users | 8,968 | 0.432 | 0.430 | −0.002 |
| Day-only users | 31,366 | 0.447 | 0.452 | +0.005 |

The difference-in-differences is **−0.007 day orders per week**, i.e. no halo. Night users were not heavier day users before launch, and they did not become heavier after. Nights neither steal day orders nor create them.

## Bonus: 4-week night demand forecast

Total night orders fell from 3,946 in week 1 to about 3,540, but that is **not** falling demand. The control group is flat or slightly rising (+9.8 orders a week). The drop is the free-delivery novelty wearing off. So the two groups are forecast separately:
- **Control:** linear trend.
- **Free delivery:** the control level plus an "excess" that decays exponentially. It halves about every **2 weeks**.

| Week since launch | 9 | 10 | 11 | 12 |
|---|---|---|---|---|
| Forecast if free delivery continues | 3,540 | 3,548 | 3,560 | 3,573 |
| Forecast if free delivery ends | 3,501 | 3,521 | 3,541 | 3,560 |
| 80% interval | 3,410–3,631 | 3,430–3,639 | 3,450–3,650 | 3,469–3,664 |

**By city, if free delivery ends (week 9 → 12):**

| City | Week 9 → week 12 |
|---|---|
| Bengaluru | 1,188 → 1,208 |
| Mumbai | 1,083 → 1,101 |
| Gurugram | 629 → 640 |
| Hyderabad | 601 → 611 |

**What this means.** Ending free delivery costs about 20–40 night orders a week, but the free-delivery group goes back to paying ₹25. Night margin before store cost rises by about **₹42–44k a week** (₹61.99 vs ₹37.26 per order on about 1,760–1,800 orders).

**Limits.** This is fitted on only 8 points. It assumes no seasonality, no change in the number of night stores, and that the novelty decay continues. The 80% interval covers fit noise, not those structural changes.

## Bonus: "ask the data"

The dashboard has a **💬 Ask the data** tab. You type a question such as *"Which city has the worst night margin?"* or *"Refund rate at night by city"*, and it answers from the cleaned orders table.

It deliberately does **not** use a language model to produce numbers. It reads the question for a metric (orders, GMV, net GMV, AOV, margin, on-time, refund rate, repeat rate, night share), filters (city, hour band, experiment group, period) and an optional breakdown (by city, band, hour, week, store, group). It then computes the answer in pandas and prints the exact filters it used. If it does not understand a question it says so and offers examples, rather than guessing. Its answers were checked against the 12-question table (e.g. Hyderabad night margin −₹52.14, night AOV ₹475.08, night repeat rate 85.72%).

---

## M7 AI judgment

**Where AI helped.** This project was built with an AI assistant (Claude). It profiled the raw data, wrote the DuckDB SQL for cleaning and the 12 questions, wrote the bootstrap experiment analysis, built the Streamlit dashboard and drafted this report.

**How it was checked.**
- The whole pipeline is rebuilt from the raw zip with one command (`python build_all.py`) and gives the same answers every run.
- **UTC fix:** after converting, the night share is the same in both source systems (16.88% app vs 16.91% legacy_pos). If the conversion were wrong, these would differ.
- **Duplicates:** the count reconciles: 3,702 = 1,133 exact copies + 2,569 orders logged by both systems.
- **Report vs dashboard:** the live dashboard's numbers were compared with the SQL answers (e.g. all-order margin ₹77.13 and Hyderabad night margin −₹52.14 in both), so the report and dashboard cannot drift apart.
- **Margin:** the night margin was rebuilt by hand from its parts (₹113.71 − ₹58 − ₹7 − ₹70.23 = −₹21.52).

**Where it was wrong.**
1. The first duplicate count used exact row matches and found only 1,133. It missed 2,569 orders that the two systems logged with different timestamps (UTC vs IST) and city spellings. They only match after those two fixes, so de-duplication has to come after normalising.
2. The first script that ran the SQL split statements on `;` and crashed on a semicolon inside a comment. It now strips comments first.
3. The headline experiment lift (+14.9%) on its own would have overstated the effect. The week-by-week check showed it falling to 0% by week 8.
