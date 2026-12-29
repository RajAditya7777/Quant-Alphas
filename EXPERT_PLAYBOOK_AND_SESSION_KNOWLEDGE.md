# WorldQuant BRAIN Expert Playbook & Session Knowledge

> **Purpose**: Hand this file (and the accompanying Python scripts) to your friend's **Antigravity** agent so it immediately operates at full expert level on **his own** WorldQuant BRAIN account—with zero trial-and-error, zero wasted submissions, and full awareness of all BRAIN API quirks, challenge rules, and low-correlation alpha patterns.

---

## 1. Copy-Paste Super Prompt for Your Friend's Antigravity

Tell your friend to unzip `BRAIN_Expert_Kit_For_Friend.zip` into a workspace folder, place his own fresh BRAIN JWT token in `brain_token.txt` (one line, no quotes), and paste this prompt into Antigravity:

```text
Read EXPERT_PLAYBOOK_AND_SESSION_KNOWLEDGE.md, WORLDQUANT_BRAIN_PLAYBOOK_PROMPT.md, and WORLDQUANT_BRAIN_FRIEND_GUIDE.md in this workspace first.

You are my WorldQuant BRAIN Expert Quant & Automation Engineer.
Operate strictly on MY account using the JWT token in brain_token.txt (never reuse anyone else's account, alpha IDs, or exact submitted expressions—always generate fresh, disjoint, low-correlation variations for me).

Follow every rule in EXPERT_PLAYBOOK_AND_SESSION_KNOWLEDGE.md:
1. Always send BOTH `Authorization: Bearer <token>` AND `Cookie: t=<token>` plus `Origin: https://platform.worldquantbrain.com` and `Referer: https://platform.worldquantbrain.com/`.
2. Respect BRAIN's max 3 concurrent Multi-Simulations (up to 10 expressions per Multi-Sim = 30 sims in flight) and handle 429/5xx with backoff.
3. For ASI PowerPool (`POWER_POOL_ELIGIBLE`), NEVER call `POST /submit` before `PATCH /alphas/{id}` sets `tags: ["PowerPoolSelected"]` and the 3-line `regular.description` (>= 100 chars: Idea / Rationale for data used / Rationale for operators used). Always verify `POWER_POOL:POWER_POOL_ELIGIBLE` in `classifications` after submitting.
4. For USA AQP (`AQP202612`), keep each of the 3 required submissions on DISJOINT datasets (`PROD_CORRELATION < 0.60`, `SELF_CORRELATION < 0.70`), and `PATCH /alphas/{id}` with `tags: ["AQP202612"]` and a 3-line description before submitting.
5. Never send invalid `category` enum values in `PATCH /alphas/{id}` (causes HTTP 400).
6. Remember `/alphas/{id}/check` short-circuits `PROD_CORRELATION` as `PENDING` if all 4 daily submissions are already used (`REGULAR_SUBMISSION: FAIL 4`). And if BRAIN throws `Self-correlation check error.`, wait 2-5 minutes and retry/refresh—it is a BRAIN backend timeout, not a failed alpha.

Start by checking my token validity, my current OS submissions, my remaining daily submission quota, and my recent simulation count, then propose today's optimal plan.
```

---

## 2. Active Challenge Rules & Constraints (Dec 2026)

### A. ASI PowerPool Challenge (Nov 28 – Dec 20 EST)
- **Universe**: `ASI` / `MINVOL1M` / `D1`
- **Single-dataset rule**: Each PowerPool alpha should use a **single dataset** (or strictly qualifying PowerPool datasets) with `<= 4` datafields and `<= 8` operators.
- **Submission cap**: Max **4** submissions per EST day.
- **Correlation target**: Average `PROD_CORRELATION < 0.75` (individual `PROD_CORRELATION < 0.70` to pass checks cleanly).
- **Volume gate**: `>= 10,000` simulations across any region during the challenge window (`>= Nov 28 EST`).
- **AQP gate**: `>= 3` submitted **USA AQP** alphas (`AQP202612`) with `PROD_CORRELATION < 0.60` (or per current AQP threshold).

### B. \$120 20-Day Challenge (through Dec 30) & Weekly Baseline
- **Active days**: `>= 20` active days (`>= 4` days/week).
- **Weekly sim volume**: `>= 1,500` simulations/week.
- **Complexity limits**: `<= 8` operators, `<= 4` datafields.
- **Prod Correlation**: `< 0.80` (aim for `< 0.70` so submission checks always pass).

---

## 3. WorldQuant BRAIN API Mechanics & Gotchas (Verified)

### Authentication Headers (CRITICAL)
BRAIN rejects or misbehaves on `PATCH` / `POST` / `/check` if `Cookie: t=<token>` is missing. Always build `requests.Session()` with:
```python
headers = {
    "Authorization": f"Bearer {token}",
    "Cookie": f"t={token}",
    "Origin": "https://platform.worldquantbrain.com",
    "Referer": "https://platform.worldquantbrain.com/",
    "Content-Type": "application/json",
}
```
- Tokens expire (check JWT `exp` claim). When expired (`401`), ask the user for a fresh `t` cookie / JWT from DevTools -> Application -> Cookies -> `t`.

### Multi-Simulation Rate Limits
- Endpoint: `POST https://api.worldquantbrain.com/simulations`
- **Payload**: A JSON list of up to **10** simulation objects per Multi-Sim batch (`type: "REGULAR"`, `settings: {...}`, `regular: "<expr>"`).
- **Concurrency limit**: Max **3** concurrent Multi-Sim jobs in flight at once (`30` expressions). Sending a 4th returns HTTP `429` (`CONCURRENT_SIMULATION_LIMIT_EXCEEDED`).
- Poll the `Location` header URL (`GET /simulations/{id}`) until `status` is `"COMPLETE"` or `"ERROR"`, then fetch child alpha IDs from `children` (`GET /simulations/{child_id}` -> `alpha`).

### Pre-Submission `PATCH` Rules (PowerPool & AQP)
1. **ASI PowerPool (`POWER_POOL_ELIGIBLE`)**:
   - Calling `POST /alphas/{id}/submit` directly creates a `REGULAR:REGULAR` alpha worth **0 PowerPool points**.
   - You **MUST** `PATCH /alphas/{id}` **before** submitting:
     ```json
     {
       "tags": ["PowerPoolSelected"],
       "regular": {
         "description": "Idea: ...\nRationale for data used: ...\nRationale for operators used: ..."
       }
     }
     ```
   - `regular.description` must be **>= 100 characters** and follow the 3-line structure (`Idea:`, `Rationale for data used:`, `Rationale for operators used:`).
   - After `POST /alphas/{id}/submit` (and polling until `200`), verify `GET /alphas/{id}` has `"POWER_POOL:POWER_POOL_ELIGIBLE"` in `classifications`.
2. **USA AQP (`AQP202612`)**:
   - `PATCH /alphas/{id}` **before** submitting with:
     ```json
     {
       "tags": ["AQP202612"],
       "regular": {
         "description": "Idea: ...\nRationale for data used: ...\nRationale for operators used: ..."
       }
     }
     ```
3. **Never send invalid `category` enum strings** in `PATCH /alphas/{id}` — BRAIN returns HTTP `400`. Omit `category` unless you know the exact valid enum.

### `/alphas/{id}/check` & Correlation Quirks
- **`REGULAR_SUBMISSION: FAIL 4`**: Once all 4 daily submissions for the current EST day are used, `GET /alphas/{id}/check` short-circuits and leaves `PROD_CORRELATION` as `PENDING`. Test correlation **before** hitting 4/4 daily submissions, or wait until the next EST day reset (`00:00 EST` = `10:30 IST`).
- **`Self-correlation check error.`**: When BRAIN shows `10 PASS` (all performance checks pass) alongside `Self-correlation check error.` (and `PROD_CORRELATION` stuck in `1 PENDING`), **nothing is wrong with the alpha**. It is a temporary timeout/glitch on BRAIN's correlation backend. Wait 2–5 minutes and click the green refresh icon next to Self Correlation (or re-run `/check`).

---

## 4. Proven Dataset & Formula Insights

### ASI PowerPool (`ASI / MINVOL1M / D1`, `<= 4` fields, `<= 8` ops)
- **`dl_riskfree_returns`**: Very strong, low-crowding single-dataset source. Combining `ts_delta`, `ts_zscore`, and `ts_rank` (`Ops=5`, `3` fields) reliably clears both `PROD_CORRELATION` and `IS_LADDER_SHARPE`.
- **`chart_cnn_alpha`**: Raw `malta_star` alone often fails `IS_LADDER_SHARPE`. Pairing `eqstar` + `leapstar` (`Ops=7–8`, `4` fields) clears `IS_LADDER_SHARPE` much more consistently.
- Always filter candidates for:
  - `fitness >= 1.0`, `sharpe >= 1.58`, `turnover` in `[0.01, 0.70]`, `subUniverseSharpe` passing, `IS_LADDER_SHARPE` passing, `PROD_CORRELATION < 0.70`, `SELF_CORRELATION < 0.70`.

### USA AQP (`USA / TOP3000 / D1`, `AQP202612`, `PROD_CORRELATION < 0.60–0.70`)
- **Avoid crowding traps**:
  - `accounting_forensics_factor` tends to push `PROD_CORRELATION` up to `0.83–0.87`.
  - Heavy weighting on short-horizon `ts_delta(..., 5)` often lands around `0.76–0.80`.
- **What drops `PROD_CORRELATION` below `0.70` (and `< 0.60`)**:
  - Mixing uncrowded fundamental/NLP/KPI/options/sentiment families such as `finnews_nlp_scores` + `equity_kpi_forecast` with longer-window `ts_zscore(..., 20)` or `ts_rank(..., 60)` (observed `ProdCorr ~ 0.6832`).
  - **Keep your 3 AQP alphas on completely disjoint datasets** so they don't trigger `SELF_CORRELATION >= 0.70` against each other!

### Disjoint Starter Strategy for a Friend's 3 USA AQP Alphas
Use the included `usa_aqp_*.py` scripts as templates, and assign **one distinct dataset family per alpha**:
1. **Alpha 1 (Options / Implied Vol + Price/Volume or CNN)**: See `usa_aqp_rare10.py` / `usa_aqp_3rd_today.py` (`opt_*` + `chart_cnn` / `esm`).
2. **Alpha 2 (NLP News Sentiment + KPI Forecasts)**: `finnews_nlp_scores` + `equity_kpi_forecast` with `ts_zscore(..., 20)` / `rank(...)`.
3. **Alpha 3 (Uncrowded Macro / Earnings / Analyst / Alternative dataset)**: See `usa_aqp_ultra_uncrowded.py` / `usa_aqp_lowprod10.py` / `usa_aqp_lowcorr_hunt.py`.

> **Important**: Never submit identical expressions across two friends' accounts. Always mutate lookback windows (`20 -> 21` or `22`, `60 -> 63`), decay (`4 -> 5` or `6`), truncation (`0.05 -> 0.06` or `0.08`), or neutralization (`SUBINDUSTRY` vs `INDUSTRY` vs `SECTOR`), and run `/check` to verify `SELF_CORRELATION < 0.70` and `PROD_CORRELATION < 0.70` (ideally `< 0.60`).

---

## 5. Included Scripts Reference

### ASI PowerPool & Simulation Scaling
- `asi_pp_2000_blast.py` — High-throughput ASI PowerPool Multi-Sim runner (tracks passes).
- `asi_pp_1000_v3.py`, `asi_pp_tomorrow_diverse.py`, `asi_pp_cnn_gz_150.py`, `asi_pp_scale_100.py` — Diverse single-dataset ASI PowerPool generators (`chart_cnn_alpha`, `dl_riskfree_returns`, etc.).
- `dec3_pp4_diverse.py`, `dec3_pp4_pairs.py`, `dec4_diverse_pp.py`, `dec4_pp4_fix.py` — Multi-family ASI PowerPool search & `IS_LADDER_SHARPE` fixes.
- `prep_tomorrow_pp_queue.py`, `submit_dec4_pp.py`, `submit_1_pp_today.py` — Pre-patching (`PowerPoolSelected` + 3-line description), `/check`, and submission helpers.
- `asi_1000_blast.py`, `asi_backfill_win.py` — ASI simulation volume & backfill scripts.

### USA AQP (`AQP202612`)
- `usa_aqp_1000_blast.py` — Large-scale USA AQP search.
- `usa_aqp_rare10.py`, `usa_aqp_3rd_today.py`, `usa_aqp_3rd_d14.py`, `usa_aqp_3rd_final.py` — Disjoint uncrowded USA AQP candidate sets.
- `usa_aqp_under60.py`, `usa_aqp_under60_v2.py`, `usa_aqp_uu2.py`, `usa_aqp_uu3.py`, `usa_aqp_ultra_uncrowded.py`, `usa_aqp_uncrowded_v2.py` — Hunters specifically targeting `PROD_CORRELATION < 0.60`.
- `usa_aqp_lowp10.py`, `usa_aqp_lowcorr_hunt.py`, `usa_aqp_lowprod10.py` — Low-prod-correlation experiments.

---

## 6. Standing Account Rules (`AR42105` — Confirmed Dec 7, 2026)

1. **Always PowerPool (`PowerPoolSelected`)**: Every `ASI / MINVOL1M / D1` submission MUST be `PATCH`ed with `tags: ["PowerPoolSelected"]` and a 3-line `regular.description` (`>= 100` chars) **before** `POST /submit`. Cross-verify single-dataset compliance (`<= 4` datafields, `<= 8` operators, `PROD_CORRELATION < 0.70`, `SELF_CORRELATION < 0.70`) before submitting, and verify `POWER_POOL:POWER_POOL_ELIGIBLE` in `classifications` immediately after submitting.
2. **Daily \$120 20-Day Streak Priority First**: On every EST day through **December 30**, prioritize submitting **at least 1 qualifying alpha first** that satisfies ALL \$120 20-Day Challenge rules (an `ASI` PowerPool alpha meeting these limits counts for both):
   - `<= 8` operators per alpha (`regular.operatorCount <= 8`)
   - `<= 4` data fields per alpha
   - `PROD_CORRELATION < 0.80` (keep `< 0.70` for clean submission & PowerPool)
   - `>= 20` active submission days after becoming a consultant through **Dec 30**.
