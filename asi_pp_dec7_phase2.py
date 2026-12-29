"""Phase 2 ASI PowerPool Builder for 2026-12-07 (AR42105).

Targets orthogonal single datasets in ASI/MINVOL1M/D1:
  - dl_riskfree_returns (negated label0 & positive label4/quantile_label)
  - ai_equity_alpha (vec_avg)
  - mmp_nlp_sentiment
  - global_seasonal_model
  - intraday_pv_feats
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE = "https://api.worldquantbrain.com"
TOKEN_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/asi_pp_dec7_phase2_results.json"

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

    # 1. dl_riskfree_returns (20 sims: negated label0 + positive label3/label4)
    for f in ["probability_label0_2quantile_20day_ohlcv", "probability_label0_2quantile_5day_ohlcv"]:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20), ("ts_delta", 10)]:
            for grp in ("sector", "industry"):
                expr = f"trade_when(rank(adv20) > 0.40, -group_rank({op}({f}, {w}), {grp}), -1)"
                cands.append(("dl_riskfree_returns", expr, asi_settings(6)))
    for f in ["probability_label4_5quantile_20day_ohlcv", "probability_label3_4quantile_60day_ohlcv", "quantile_label_5bucket_20day_ohlcv", "quantile_label_4bucket_20day_ohlcv"]:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
            expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f}, {w}), industry), -1)"
            cands.append(("dl_riskfree_returns", expr, asi_settings(6)))

    # 2. ai_equity_alpha (20 sims, VECTOR -> vec_avg)
    ai_fields = [
        "accounting_forensics_factor",
        "alpha_excess_return_forecast",
        "alpha_score",
        "accruals_analysis_factor",
        "analyst_coverage_density_metric",
    ]
    for f in ai_fields:
        for sign in ("", "-"):
            for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
                expr = f"trade_when(rank(adv20) > 0.40, {sign}group_rank({op}(vec_avg({f}), {w}), industry), -1)"
                cands.append(("ai_equity_alpha", expr, asi_settings(6)))

    # 3. mmp_nlp_sentiment (20 sims)
    nlp_fields = [
        "avg_bullish_topic_score",
        "average_raise_price_target_mention",
        "average_bearish_mention_score",
        "advertisement_mention_total",
        "average_lower_price_target_mention",
    ]
    for f in nlp_fields:
        for sign in ("", "-"):
            for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
                expr = f"trade_when(rank(adv20) > 0.40, {sign}group_rank({op}({f}, {w}), industry), -1)"
                cands.append(("mmp_nlp_sentiment", expr, asi_settings(6)))

    # 4. global_seasonal_model (20 sims)
    gsm_fields = [
        "analyst_120d_5bucket_confidence_score_0",
        "analyst_120d_5bucket_prob_label_3",
        "analyst_120d_5bucket_confidence_score_4",
        "analyst_60d_return_quantile5",
        "analyst_120d_5bucket_prob_label_4",
    ]
    for f in gsm_fields:
        for sign in ("", "-"):
            for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
                expr = f"trade_when(rank(adv20) > 0.40, {sign}group_rank({op}({f}, {w}), industry), -1)"
                cands.append(("global_seasonal_model", expr, asi_settings(6)))

    # 5. intraday_pv_feats (10 sims)
    for fld in ["ask_price_30m_pre_close_2", "ask_price_60m_pre_close_2", "ask_price_30m_post_open"]:
        for w in (20, 60):
            for dec in (6, 8):
                if len([c for c in cands if c[0] == "intraday_pv_feats"]) >= 10:
                    break
                expr = f"trade_when(rank(adv20) > 0.65, -group_rank(ts_zscore((close - {fld}) / (close + 0.0001), {w}), industry), -1)"
                cands.append(("intraday_pv_feats", expr, asi_settings(dec)))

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
    print(f"Phase 2: {len(cands)} candidates in {len(batches)} batches (max 2 concurrent).", flush=True)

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
                    print(f"[P2 Batch {bid}] ERROR: {err}", flush=True)
                else:
                    total_sims += len(res)
                    all_results.extend(res)
                    new_p = [x for x in res if x["strict_pass"]]
                    passers.extend(new_p)
                    print(
                        f"[P2 Batch {bid}] +{len(res)} sims (total={total_sims}/{len(cands)}) | "
                        f"new strict passes={len(new_p)} (total passers={len(passers)})",
                        flush=True,
                    )
                    for p in new_p:
                        print(f"   PASS: {p['id']} [{p['dataset']}] sh={p['sharpe']} fit={p['fitness']} ops={p['ops']} to={p['turnover']}", flush=True)
                    with open(OUT_FILE, "w") as f:
                        json.dump({"total_sims": total_sims, "passers": passers, "all": all_results}, f, indent=2)

    print(f"PHASE 2 DONE! Total sims={total_sims}, Strict passers={len(passers)}", flush=True)


if __name__ == "__main__":
    main()
