"""ASI PowerPool Builder & Submitter for 2026-12-07 (AR42105).

Runs >= 260 ASI/MINVOL1M/D1 simulations (27 batches x 10) using at most
2 concurrent Multi-Simulation slots, across 3 datasets:
  - dl_riskfree_returns
  - chart_cnn_alpha (eqstar + leapstar)
  - continuation_score
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE = "https://api.worldquantbrain.com"
TOKEN_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/asi_pp_dec7_results.json"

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
                wait = min(60.0, float(r.headers.get("Retry-After", 5 * (attempt + 1))))
                time.sleep(wait)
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

    # 1. dl_riskfree_returns (90 sims)
    rf_fields = [
        "probability_label0_2quantile_20day_ohlcv",
        "probability_label0_2quantile_5day_ohlcv",
        "probability_label1_5quantile_20day_ohlcv",
        "probability_label1_5quantile_60day_ohlcv",
        "probability_label3_4quantile_20day_ohlcv_2",
        "probability_label3_4quantile_60day_ohlcv",
        "probability_label4_5quantile_20day_ohlcv",
        "quantile_label_4bucket_20day_ohlcv",
        "quantile_label_5bucket_20day_ohlcv",
        "quantile_label_3bucket_60day_ohlcv",
    ]
    rf_ops = [
        ("ts_rank", 60),
        ("ts_rank", 126),
        ("ts_zscore", 20),
        ("ts_zscore", 60),
        ("ts_delta", 10),
        ("ts_delta", 20),
    ]
    for f in rf_fields:
        for op, w in rf_ops:
            for grp in ("industry", "sector"):
                for dec in (6, 8):
                    if len([c for c in cands if c[0] == "dl_riskfree_returns"]) >= 90:
                        break
                    expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f}, {w}), {grp}), -1)"
                    cands.append(("dl_riskfree_returns", expr, asi_settings(dec)))

    # 2. chart_cnn_alpha eqstar + leapstar (90 sims)
    eq_fields = [
        "imgfeat_asi_eqstar6f3d1",
        "imgfeat_asi_eqstar5f2d1",
        "imgfeat_asi_eqstar6f1d1",
        "imgfeat_asi_eqstar6f2d1",
        "imgfeat_asi_eqstar5f3d1",
    ]
    leap_fields = [
        "imgfeat_asi_leapstar3f1d1",
        "imgfeat_asi_leapstar3f2d1",
        "imgfeat_asi_leapstar3f3d1",
        "imgfeat_asi_leapstar6f1d1",
        "imgfeat_asi_leapstar6f2d1",
    ]
    for f1 in eq_fields:
        for f2 in leap_fields:
            for op, w in [("ts_rank", 60), ("ts_zscore", 20), ("ts_delta", 10)]:
                for grp in ("industry", "subindustry", "sector"):
                    for dec in (4, 6):
                        if len([c for c in cands if c[0] == "chart_cnn_alpha"]) >= 90:
                            break
                        expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f1}, {w}), {grp}) + group_rank({f2}, {grp}), -1)"
                        cands.append(("chart_cnn_alpha", expr, asi_settings(dec)))

    # 3. continuation_score (90 sims)
    cont_singles = [
        "ascending_channel_similarity_recent",
        "ascending_channel_similarity_dispersion",
        "ascending_channel_similarity_middle",
        "ascending_channel_similarity_percentile_95",
        "gap_up_continuation_similarity_average",
        "gap_down_continuation_similarity_average",
        "avg_similarity_continuation_gap_up",
        "avg_similarity_continuation_gap_down",
        "recent_similarity_bullish_pennant",
        "recent_similarity_bearish_pennant",
    ]
    cont_pairs = [
        ("gap_up_continuation_similarity_average", "gap_down_continuation_similarity_average"),
        ("avg_similarity_continuation_gap_up", "avg_similarity_continuation_gap_down"),
        ("recent_similarity_bullish_pennant", "recent_similarity_bearish_pennant"),
        ("ascending_channel_similarity_recent", "ascending_channel_similarity_middle"),
        ("gap_up_continuation_similarity_maximum", "gap_down_continuation_similarity_average"),
    ]
    for f in cont_singles:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20), ("ts_delta", 10)]:
            for grp in ("industry", "sector"):
                for dec in (6, 8):
                    if len([c for c in cands if c[0] == "continuation_score"]) >= 60:
                        break
                    expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f}, {w}), {grp}), -1)"
                    cands.append(("continuation_score", expr, asi_settings(dec)))

    for f1, f2 in cont_pairs:
        for op, w in [("ts_rank", 60), ("ts_zscore", 20), ("ts_delta", 10)]:
            for grp in ("industry", "sector"):
                for dec in (6, 8):
                    if len([c for c in cands if c[0] == "continuation_score"]) >= 90:
                        break
                    expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f1} - {f2}, {w}), {grp}), -1)"
                    cands.append(("continuation_score", expr, asi_settings(dec)))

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
    print(f"Prepared {len(cands)} candidates in {len(batches)} batches (max 2 concurrent).", flush=True)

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
                    print(f"[Batch {bid}] ERROR: {err}", flush=True)
                else:
                    total_sims += len(res)
                    all_results.extend(res)
                    new_p = [x for x in res if x["strict_pass"]]
                    passers.extend(new_p)
                    print(
                        f"[Batch {bid}] +{len(res)} sims (total={total_sims}/{len(cands)}) | "
                        f"new strict passes={len(new_p)} (total passers={len(passers)})",
                        flush=True,
                    )
                    for p in new_p:
                        print(f"   PASS: {p['id']} [{p['dataset']}] sh={p['sharpe']} fit={p['fitness']} ops={p['ops']} to={p['turnover']}", flush=True)
                    with open(OUT_FILE, "w") as f:
                        json.dump({"total_sims": total_sims, "passers": passers, "all": all_results}, f, indent=2)

    print(f"DONE! Total sims={total_sims}, Strict passers={len(passers)}", flush=True)


if __name__ == "__main__":
    main()
