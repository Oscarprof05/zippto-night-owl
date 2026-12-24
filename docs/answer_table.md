# Answer table: Zippto Night Owl

Definitions: night = orders placed 00:00–03:59 IST; since launch = on/after 28 Sep 2026 00:00 IST;
base = cleaned DELIVERED orders. Every query is in `sql/02_answers.sql` (run `python run_answers.py`).

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | 1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52 |
| 3 | Night share of orders since launch | **16.89%** (29,343 of 173,726) |
| 4 | AOV since launch | Night **₹475.08** · Day **₹575.30** |
| 5 | On-time % since launch | Night **80.31%** · Day **66.58%** |
| 6 | Contribution margin / order since launch | Night **−₹21.52** · Day **₹97.17** |
| 7 | City with most negative CM / night order | **Hyderabad (−₹52.14)**, then Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77 |
| 8 | Night repeat rate | **85.72%** of 8,968 night customers placed 2+ night orders |
| 9 | Refund rate since launch | Night **2.72%** · Day **1.81%** |
| 10 | Duplicate order rows removed | **3,702** |
| 11 | Raw rows stamped in UTC | **102,224** (all `legacy_pos` rows) |
| 12 | Night orders per assigned user | Free delivery **0.7467** (15,754 / 21,098) · Control **0.6501** (13,589 / 20,902) · **Lift +14.85%** |

## Judgement calls
- **Q6 margin build (night):** net revenue ₹113.71 (= 22% × (GMV − discount) + delivery fee) − rider ₹58 − packaging ₹7 − night store cost ₹70.23 = **−₹21.52**. Store cost = 16 night-enabled stores × 56 nights (28 Sep–22 Nov) × ₹2,300 = ₹20,60,800, spread over night orders. Refunds are not deducted (the cost sheet formula does not include them).
- **Q10:** 3,702 = 1,133 exact copies + 2,569 orders logged by *both* systems (same order, one stamped in UTC, sometimes a different city spelling). 17 of the 3,702 are test-order duplicates. If you remove test orders first, the count is 3,685.
- **Refunds** are attached to their parent order (`O123-R` → `O123`), so they inherit the parent's city, night/day band and period, not the refund's own timestamp.
