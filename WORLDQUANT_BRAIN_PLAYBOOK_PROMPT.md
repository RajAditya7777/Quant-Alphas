# WorldQuant BRAIN Alpha Research, Multi-Sim & Submission Playbook (Agent Prompt)

Use this file as a **system/task prompt** for your AI coding agent (or as a step-by-step engineering guide) to discover, simulate, debug, and submit WorldQuant BRAIN alphas for **ASI PowerPool** and **USA TOP3000**.

---

## 1. Non-Negotiable Rules & Weekly Eligibility Constraints

Before simulating or submitting any alpha, enforce these hard constraints:
1. **≤ 4 Data Fields per alpha** (including `adv20` and grouping fields like `industry`/`subindustry`/`sector`/`country`).
2. **≤ 8 Operators per alpha** (`regular.operatorCount <= 8`, counting every function and arithmetic/comparison operator). *One alpha over the limit breaks the weekly check.*
3. **Zero `FAIL` IS Checks:** All checks (`LOW_SHARPE`, `LOW_FITNESS`, `LOW_TURNOVER`, `HIGH_TURNOVER`, `IS_LADDER_SHARPE`, `LOW_SUB_UNIVERSE_SHARPE`, `LOW_ASI_JPN_SHARPE`, `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO`, `LOW_ROBUST_UNIVERSE_RETURNS`, `CONCENTRATED_WEIGHT`) must pass.
4. **Correlation Discipline:**
   - `SELF_CORRELATION < 0.70` and `PROD_CORRELATION < 0.70` (keep weekly average `< 0.75`–`0.80`; `< 0.60` for USA AQP).
   - Never submit clones/tweaks of the same formula — rotate across orthogonal dataset families.
5. **Weekly Volume & Cadence:**
   - `≥ 4` days with a submission each week.
   - `≥ 1,500` simulations each week (use **10× Multi-Simulations** to scale fast).
6. **Auth Hygiene:** Store the user's fresh JWT in `brain_token.txt` (never hardcode it in scripts). If any request returns `401`, stop and ask the user for a fresh JWT.

---

## 2. How I Think: Alpha Design & Systematic Check Debugging

### Step A: Discover Valid Fields First (Never Guess)
Always query `/data-fields` before writing formulas:
- Endpoint: `GET https://api.worldquantbrain.com/data-fields?dataset.id=<DS>&instrumentType=EQUITY&region=ASI&delay=1&universe=MINVOL1M&limit=10&order=-alphaCount`
- Check each field's:
  - **`type`**: `MATRIX` works directly in `ts_rank(...)` and `group_rank(...)`; `VECTOR` must be wrapped in `vec_avg(...)` first.
  - **`coverage`**: Prefer `0.90–1.00` for ASI (`MINVOL1M`) to avoid micro-cap NaN distortion.

### Step B: Proven Strict Templates (`≤ 4` Fields, `≤ 8` Operators)
Keep formulas minimal, economic, and strictly under the operator/field cap:

1. **5-Operator / 3-Field Single-Signal Template (`operatorCount = 5`):**
   ```
   trade_when(rank(adv20) > 0.40, group_rank(ts_rank(<FIELD_1>, 60), industry), -1)
   ```
2. **6-Operator / 4-Field Orthogonal Pair Template (`operatorCount = 6`):**
   ```
   trade_when(rank(adv20) > 0.40, group_rank(<FIELD_1>, subindustry) + group_rank(<FIELD_2>, subindustry), -1)
   ```
   - Grouping options to diversify correlation: `industry`, `subindustry`, `sector`, `country`.
   - High-performing ASI D1 fields (`cov = 1.0`):
     - `dl_riskfree_returns`: `probability_label2_3quantile_20day_ohlcv`, `probability_label2_3quantile_5day_ohlcv`, `quantile_label_1bucket_20day_ohlcv`, `quantile_label_1bucket_5day_ohlcv_2`
     - `chart_cnn_alpha`: `img_feat1_malta_star4_asi_d1`, `imgfeat_asi_leapstar3f1d1`, `img_feat2_malta_star1b1_asi_d1`, `img_feat2_malta_star2_asi_d1`, `imgfeat_asi_leapstar3f2d1`
     - `continuation_score`: `ascending_channel_similarity_recent`, `drop_after_rise_95th_similarity`
     - `ai_equity_alpha` (`VECTOR` → wrap with `vec_avg(...)`): `projected_excess_return`, `accounting_forensics_factor`, `analyst_sentiment_shift_score`

### Step C: How to Fix Failing IS Checks (Diagnostic Playbook)
When a simulation fails an IS check, apply the exact targeted fix rather than random guessing:
- **`IS_LADDER_SHARPE` fails (`2022–2024` weak in ASI):**
  - Use `neutralization: "COUNTRY"` + `nanHandling: "ON"` (instead of `INDUSTRY` + `OFF`).
- **`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` or `LOW_ROBUST_UNIVERSE_RETURNS` fails:**
  - Illiquid micro-caps in `MINVOL1M` are inflating base Sharpe relative to the Robust Universe.
  - Fix by tightening the liquidity gate `trade_when(rank(adv20) > 0.40, ..., -1)` (or `0.42–0.45`), or grouping inside `industry` / `subindustry` / `sector` under `COUNTRY` neutralization.
- **`LOW_ASI_JPN_SHARPE` fails:**
  - Blend in a strong Japan-covered signal (`chart_cnn_alpha` or `dl_riskfree_returns`) or lower the `adv20` gate slightly (`0.45 -> 0.38–0.40`).
- **`LOW_FITNESS` or `HIGH_TURNOVER` fails:**
  - Increase `decay` (`4 -> 6` or `8`) or increase `ts_rank` window (`20 -> 60`).

---

## 3. How to Calculate & Simulate at Scale (10× Multi-Simulations)

WorldQuant BRAIN allows **up to 10 simulation payloads per `POST /simulations` array** (and `~2` concurrent Multi-Sim parents = `20` sims in flight at once).

### Standard Settings (`ASI / D1 / MINVOL1M`)
```json
{
  "type": "REGULAR",
  "settings": {
    "instrumentType": "EQUITY",
    "region": "ASI",
    "universe": "MINVOL1M",
    "delay": 1,
    "decay": 4,
    "neutralization": "COUNTRY",
    "truncation": 0.08,
    "pasteurization": "ON",
    "unitHandling": "VERIFY",
    "nanHandling": "ON",
    "language": "FASTEXPR",
    "visualization": false
  },
  "regular": "<FORMULA>"
}
```
*(For `USA`, use `"region": "USA"`, `"universe": "TOP3000"`, `"neutralization": "SUBINDUSTRY"` or `"INDUSTRY"`.)*

### Multi-Sim Execution Flow
1. Send a JSON list `[payload_1, ..., payload_10]` to `POST https://api.worldquantbrain.com/simulations`.
2. Read the `Location` header → `multi_sim_id`.
3. Poll `GET /simulations/{multi_sim_id}` until `children` (list of 10 child simulation IDs) appears.
4. Poll each `GET /simulations/{child_id}` until `status in ("COMPLETE", "WARNING")` and `alpha` ID is present.
5. Fetch `GET /alphas/{alpha_id}`:
   - Check `regular.operatorCount <= 8`.
   - Check `is.checks` has **0** items with `result == "FAIL"`.
   - Save passing alphas to a local JSON bank (`asi_strict_bank.json`), sorted by `is.sharpe` descending.
6. Handle `429` with `Retry-After` sleep and `502/503/504` with short backoff.

---

## 4. How to Submit Alphas Safely

1. Pick the highest-Sharpe **unsubmitted** alpha from `asi_strict_bank.json` that uses a **different dataset/grouping** from your recent `OS` alphas (to keep `SELF_CORRELATION` and `PROD_CORRELATION` low).
2. Send `POST https://api.worldquantbrain.com/alphas/{alpha_id}/submit`.
3. Poll `GET https://api.worldquantbrain.com/alphas/{alpha_id}/submit` every `5s`:
   - While any check has `result == "PENDING"`, keep polling.
   - If any check has `result == "FAIL"` (e.g., `PROD_CORRELATION` or `SELF_CORRELATION`), stop polling that alpha and automatically move to the next orthogonal candidate in your bank.
   - Do **not** spam `POST /submit` in tight loops or you will hit BRAIN's `/submit` rate/daily cap (`429` / `403`).
4. Confirm final submission by fetching `GET https://api.worldquantbrain.com/alphas/{alpha_id}` and verifying `stage == "OS"` and `status == "ACTIVE"`.

---

## 5. Copy-Paste Prompt for Your Friend's AI Agent

```text
You are my WorldQuant BRAIN quantitative research & automation engineer.
Auth token is in `brain_token.txt` (use both `Authorization: Bearer <token>` and `Cookie: t=<token>`). If any API call returns 401, stop and ask me for a fresh JWT token.

Follow these strict rules for EVERY alpha you create and submit:
1. <= 4 data fields per alpha (including adv20 and grouping fields).
2. <= 8 operators per alpha (`regular.operatorCount <= 8`). Never exceed 8 operators.
3. Zero FAIL checks in `is.checks` (must pass Sharpe, Fitness, Turnover, IS_LADDER_SHARPE, LOW_ASI_JPN_SHARPE, LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO, LOW_ROBUST_UNIVERSE_RETURNS).
4. Keep correlations low by rotating orthogonal datasets (`dl_riskfree_returns`, `chart_cnn_alpha`, `ai_equity_alpha` via `vec_avg`, `continuation_score`, `fundamental23`, `analyst4`) and groupings (`industry`, `subindustry`, `sector`, `country`).

Workflow:
- Discover accessible fields via `/data-fields` first; check `type` (MATRIX vs VECTOR) and `coverage`.
- Use 10-payload Multi-Simulations (`POST /simulations` with a 10-item array, max 2 concurrent Multi-Sims) to generate and bank passing alphas into `asi_strict_bank.json`.
- Fix failing checks systematically (`COUNTRY` + `nanHandling: ON` for Ladder Sharpe; `trade_when(rank(adv20) > 0.40, ..., -1)` for Robust Universe; `decay: 6` for Fitness/Turnover).
- Submit 1 passing orthogonal alpha per day via `POST /alphas/{id}/submit`, polling until `stage == "OS"` and `status == "ACTIVE"`, automatically falling back to the next orthogonal banked alpha if `PROD_CORRELATION` or `SELF_CORRELATION` fails.
```
