"""Phase 6 ASI PowerPool Builder for 2026-12-07 (AR42105).

Targets:
  - imbalance5 high-liquidity refinement (10 sims)
  - other335 (10 sims)
  - sentiment27 (10 sims, vec_avg)
  - news18 (10 sims, vec_avg)
  - model38 (10 sims)
  - other176 (10 sims)
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE = "https://api.worldquantbrain.com"
TOKEN_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/asi_pp_dec7_phase6_results.json"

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

    # 1. imbalance5 high-liquidity refinement (10 sims)
    for adv in ("0.45", "0.50", "0.55"):
        for grp in ("sector", "industry"):
            cands.append(("imbalance5", f"trade_when(rank(adv20) > {adv}, group_rank(ts_rank(imb5_score, 60), {grp}), -1)", asi_settings(6)))
    for adv in ("0.45", "0.50"):
        for w in (40, 90):
            cands.append(("imbalance5", f"trade_when(rank(adv20) > {adv}, group_zscore(ts_rank(imb5_score, {w}), sector), -1)", asi_settings(6)))

    # 2. other335 (10 sims)
    o335_fields = [
        "oth335_combined_all_region_linear",
        "oth335_combined_all_region_mind",
        "oth335_hc_combined_all_region_linear",
        "oth335_hc_combined_all_region_mind",
    ]
    for f in o335_fields:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
            cands.append(("other335", f"trade_when(rank(adv20) > 0.40, group_rank({op}({f}, {w}), industry), -1)", asi_settings(6)))
    cands.append(("other335", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(oth335_combined_all_region_linear, 60), sector), -1)", asi_settings(6)))
    cands.append(("other335", "trade_when(rank(adv20) > 0.40, group_zscore(ts_zscore(oth335_combined_all_region_linear, 20), sector), -1)", asi_settings(6)))

    # 3. sentiment27 (10 sims, VECTOR -> vec_avg)
    for f in ["snt27_avgranking_22", "snt27_dltcc_38"]:
        for sign in ("", "-"):
            for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
                cands.append(("sentiment27", f"trade_when(rank(adv20) > 0.40, {sign}group_rank({op}(vec_avg({f}), {w}), industry), -1)", asi_settings(6)))
    cands.append(("sentiment27", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(vec_avg(snt27_avgranking_22), 120), sector), -1)", asi_settings(8)))
    cands.append(("sentiment27", "trade_when(rank(adv20) > 0.40, -group_rank(ts_rank(vec_avg(snt27_avgranking_22), 120), sector), -1)", asi_settings(8)))

    # 4. news18 (10 sims, VECTOR -> vec_avg)
    for f in ["nws18_acb", "nws18_sse", "nws18_nip", "nws18_qmb"]:
        for sign in ("", "-"):
            cands.append(("news18", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank(vec_avg({f}), 60), industry), -1)", asi_settings(6)))
    cands.append(("news18", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(vec_avg(nws18_acb), 20), industry), -1)", asi_settings(6)))
    cands.append(("news18", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore(vec_avg(nws18_acb), 20), industry), -1)", asi_settings(6)))

    # 5. model38 (10 sims)
    for f in ["dividend_yield_relative_score", "buyback_yield_relative_score_float", "global_relative_valuation_score"]:
        for sign in ("", "-"):
            cands.append(("model38", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_rank({f}, 60), industry), -1)", asi_settings(6)))
    for f in ["dividend_yield_relative_score", "global_relative_valuation_score"]:
        for sign in ("", "-"):
            cands.append(("model38", f"trade_when(rank(adv20) > 0.40, {sign}group_rank(ts_zscore({f}, 20), sector), -1)", asi_settings(6)))

    # 6. other176 (10 sims)
    for f in ["oth176_lmt_close_eq_score", "oth176_eq_medium", "oth176_eq_hedge", "oth176_hc_eq_hedge"]:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20)]:
            cands.append(("other176", f"trade_when(rank(adv20) > 0.40, group_rank({op}({f}, {w}), industry), -1)", asi_settings(6)))
    cands.append(("other176", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(oth176_lmt_close_eq_score, 60), sector), -1)", asi_settings(6)))
    cands.append(("other176", "trade_when(rank(adv20) > 0.40, group_zscore(ts_zscore(oth176_eq_medium, 60), sector), -1)", asi_settings(6)))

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
    print(f"Phase 6: {len(cands)} candidates in {len(batches)} batches (max 2 concurrent).", flush=True)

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
                    print(f"[P6 Batch {bid}] ERROR: {err}", flush=True)
                else:
                    total_sims += len(res)
                    all_results.extend(res)
                    new_p = [x for x in res if x["strict_pass"]]
                    passers.extend(new_p)
                    print(
                        f"[P6 Batch {bid}] +{len(res)} sims (total={total_sims}/{len(cands)}) | "
                        f"new strict passes={len(new_p)} (total passers={len(passers)})",
                        flush=True,
                    )
                    for p in new_p:
                        print(f"   PASS: {p['id']} [{p['dataset']}] sh={p['sharpe']} fit={p['fitness']} ops={p['ops']} to={p['turnover']}", flush=True)
                    with open(OUT_FILE, "w") as f:
                        json.dump({"total_sims": total_sims, "passers": passers, "all": all_results}, f, indent=2)

    print(f"PHASE 6 DONE! Total sims={total_sims}, Strict passers={len(passers)}", flush=True)


if __name__ == "__main__":
    main()
