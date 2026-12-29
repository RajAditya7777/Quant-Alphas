"""Phase 7 ASI PowerPool Builder for 2026-12-07 (AR42105).

Targets 6 more orthogonal single datasets in ASI/MINVOL1M/D1:
  - price_signal_dl (10 sims)
  - pattern_scores (10 sims)
  - multifactor_return_pred (10 sims)
  - predictive_starmine (10 sims)
  - model26 (10 sims)
  - risk70 (10 sims)
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE = "https://api.worldquantbrain.com"
TOKEN_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/asi_pp_dec7_phase7_results.json"

REQUIRED_CHECKS = {
    "LOW_SHARPE",
    "LOW_FITNESS",
    "LOW_TURNOVER",
    "HIGH_TURNOVER",
    "CONCENTRATED_WEIGHT",
    "LOW_SUB_UNIVERSE_SHARPE",
    "IS_LADDER_SHARPE",
    "LOW_ASI_JPN_SHARPE",
    "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO",
    "LOW_ROBUST_UNIVERSE_RETURNS",
}


def make_session():
    t = open(TOKEN_FILE).read().strip()
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {t}",
        "Cookie": f"t={t}",
        "Origin": "https://platform.worldquantbrain.com",
        "Referer": "https://platform.worldquantbrain.com/",
        "Content-Type": "application/json",
    })
    return s


def req(s, method, url, **kw):
    kw.setdefault("timeout", 60)
    for attempt in range(12):
        try:
            r = s.request(method, url, **kw)
            if r.status_code == 401:
                raise SystemExit("401 Unauthorized: token expired")
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(60.0, float(r.headers.get("Retry-After", 5 * (attempt + 1)))))
                continue
            return r
        except requests.RequestException:
            time.sleep(3 * (attempt + 1))
    return None


def asi_settings(decay=6):
    return {
        "instrumentType": "EQUITY",
        "region": "ASI",
        "universe": "MINVOL1M",
        "delay": 1,
        "decay": decay,
        "neutralization": "COUNTRY",
        "truncation": 0.08,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "ON",
        "language": "FASTEXPR",
        "visualization": False,
    }


def build_candidates():
    cands = []

    # 1. price_signal_dl (10 sims)
    for f in ["normalized_trend_indicator_0", "normalized_trend_indicator_2", "normalized_volume_indicator_6", "normalized_trend_indicator_3"]:
        for sign in ("", "-"):
            cands.append(("price_signal_dl", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 60), industry), -1)", asi_settings(6)))
    cands.append(("price_signal_dl", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(normalized_trend_indicator_0, 20), sector), -1)", asi_settings(6)))
    cands.append(("price_signal_dl", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore(normalized_trend_indicator_0, 20), sector), -1)", asi_settings(6)))

    # 2. pattern_scores (10 sims)
    for f in ["asc_triangle_down_mean_simscore_lookback120", "asc_triangle_min_simscore_lookback120", "asc_triangle_mean_simscore_lookback120", "adaptive_similarity_upward_breakaway_gap_120"]:
        for sign in ("", "-"):
            cands.append(("pattern_scores", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 60), industry), -1)", asi_settings(6)))
    cands.append(("pattern_scores", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(asc_triangle_down_mean_simscore_lookback120, 20), sector), -1)", asi_settings(6)))
    cands.append(("pattern_scores", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore(asc_triangle_down_mean_simscore_lookback120, 20), sector), -1)", asi_settings(6)))

    # 3. multifactor_return_pred (10 sims)
    for f in ["alt3_short_hedge_5d_q5_confidence_score", "alt2_short_hedge_60d_q5_confidence_score", "alt2_short_hedge_5d_q5_confidence_score", "alt2_short_term_hedge_signal_5d_q1"]:
        for sign in ("", "-"):
            cands.append(("multifactor_return_pred", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 60), industry), -1)", asi_settings(6)))
    cands.append(("multifactor_return_pred", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(alt3_short_hedge_5d_q5_confidence_score, 20), sector), -1)", asi_settings(6)))
    cands.append(("multifactor_return_pred", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore(alt3_short_hedge_5d_q5_confidence_score, 20), sector), -1)", asi_settings(6)))

    # 4. predictive_starmine (10 sims)
    for f in ["actual_last_year_earnings_6", "actual_last_year_revenue_2", "actual_last_year_earnings_2", "actual_last_year_ebitda_2"]:
        for sign in ("", "-"):
            cands.append(("predictive_starmine", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 120), industry), -1)", asi_settings(8)))
    cands.append(("predictive_starmine", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(actual_last_year_earnings_6, 20), sector), -1)", asi_settings(8)))
    cands.append(("predictive_starmine", "trade_when(rank(adv20) > 0.40, -group_rank(ts_delta(actual_last_year_earnings_6, 20), sector), -1)", asi_settings(8)))

    # 5. model26 (10 sims)
    for f in ["analyst_recommendation_component", "analyst_revision_primary_earnings_score", "analyst_revision_revenue_score", "actual_vs_predicted_earnings_surprise_pct_lastq"]:
        for sign in ("", "-"):
            cands.append(("model26", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 60), industry), -1)", asi_settings(6)))
    cands.append(("model26", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(analyst_recommendation_component, 20), sector), -1)", asi_settings(6)))
    cands.append(("model26", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(analyst_revision_primary_earnings_score, 20), sector), -1)", asi_settings(6)))

    # 6. risk70 (10 sims)
    for f in ["hedge_fund_ownership_percentage", "hedge_fund_number_owners", "current_market_cap_usd", "apacm6_total_market_cap_usd"]:
        for sign in ("", "-"):
            cands.append(("risk70", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 120), industry), -1)", asi_settings(8)))
    cands.append(("risk70", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(hedge_fund_ownership_percentage, 20), sector), -1)", asi_settings(8)))
    cands.append(("risk70", "trade_when(rank(adv20) > 0.40, -group_rank(ts_delta(hedge_fund_ownership_percentage, 20), sector), -1)", asi_settings(8)))

    return cands


def run_batch(batch_id, batch):
    s = make_session()
    payload = [{"type": "REGULAR", "settings": st, "regular": ex} for _, ex, st in batch]
    while True:
        r = req(s, "POST", f"{BASE}/simulations", data=json.dumps(payload))
        if r is not None and r.status_code == 201:
            loc = r.headers["Location"]
            break
        if r is not None and (r.status_code == 429 or "CONCURRENT" in r.text.upper()):
            time.sleep(15)
            continue
        return batch_id, [], f"POST failed: {r.status_code if r else 'None'} {r.text[:150] if r else ''}"

    while True:
        time.sleep(6)
        r = req(s, "GET", loc)
        if r is None or not r.text.strip():
            continue
        d = r.json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "FAIL", "WARNING"):
            children = d.get("children", [])
            results = []
            for idx, cid in enumerate(children):
                cr = req(s, "GET", f"{BASE}/simulations/{cid}")
                if cr is None:
                    continue
                cd = cr.json()
                aid = cd.get("alpha")
                if not aid:
                    continue
                ar = req(s, "GET", f"{BASE}/alphas/{aid}")
                if ar is None:
                    continue
                ad = ar.json()
                isd = ad.get("is", {})
                checks = {c["name"]: c["result"] for c in isd.get("checks", [])}
                fails = [k for k, v in checks.items() if v == "FAIL"]
                ops = ad.get("regular", {}).get("operatorCount")
                sh = isd.get("sharpe")
                fit = isd.get("fitness")
                to = isd.get("turnover")
                req_ok = all(checks.get(k) == "PASS" for k in REQUIRED_CHECKS)
                strict_pass = (
                    not fails
                    and req_ok
                    and ops is not None and ops <= 8
                    and sh is not None and sh >= 1.58
                    and fit is not None and fit >= 1.0
                )
                results.append({
                    "id": aid,
                    "dataset": batch[idx][0],
                    "expr": batch[idx][1],
                    "decay": batch[idx][2]["decay"],
                    "sharpe": sh,
                    "fitness": fit,
                    "turnover": to,
                    "ops": ops,
                    "fails": fails,
                    "strict_pass": strict_pass,
                })
            return batch_id, results, None


def main():
    cands = build_candidates()
    batches = [cands[i:i + 10] for i in range(0, len(cands), 10)]
    print(f"Phase 7: {len(cands)} candidates in {len(batches)} batches (max 2 concurrent).", flush=True)

    all_results = []
    passers = []
    total_sims = 0
    lock = threading.Lock()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {pool.submit(run_batch, i, b): i for i, b in enumerate(batches)}
        for fut in as_completed(futs):
            bid, res, err = fut.result()
            with lock:
                if err:
                    print(f"[P7 Batch {bid}] ERROR: {err}", flush=True)
                else:
                    total_sims += len(res)
                    all_results.extend(res)
                    new_p = [x for x in res if x["strict_pass"]]
                    passers.extend(new_p)
                    print(
                        f"[P7 Batch {bid}] +{len(res)} sims (total={total_sims}/{len(cands)}) | "
                        f"new strict passes={len(new_p)} (total passers={len(passers)})",
                        flush=True,
                    )
                    for p in new_p:
                        print(f"   PASS: {p['id']} [{p['dataset']}] sh={p['sharpe']} fit={p['fitness']} ops={p['ops']} to={p['turnover']}", flush=True)
                    with open(OUT_FILE, "w") as f:
                        json.dump({"total_sims": total_sims, "passers": passers, "all": all_results}, f, indent=2)

    print(f"PHASE 7 DONE! Total sims={total_sims}, Strict passers={len(passers)}", flush=True)


if __name__ == "__main__":
    main()
