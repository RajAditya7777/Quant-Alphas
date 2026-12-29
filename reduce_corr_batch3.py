import json
import os
import time
import requests

from reduce_corr_batch2 import req, BASE, mk_usa, WINNERS_PATH

IS_REQUIRED_PASS = {
    "LOW_SHARPE",
    "LOW_FITNESS",
    "LOW_TURNOVER",
    "HIGH_TURNOVER",
    "CONCENTRATED_WEIGHT",
    "LOW_SUB_UNIVERSE_SHARPE",
    "IS_LADDER_SHARPE",
}


def is_strict_pass(checks, sh, fit, ops):
    if ops is None or ops > 8 or not sh or sh < 1.58 or not fit or fit < 1.0:
        return False, ["METRICS_OR_OPS"]
    by_name = {c.get("name"): c.get("result") for c in checks}
    bad = []
    for name, res in by_name.items():
        if res == "FAIL":
            bad.append(f"{name}:{res}")
        elif (name in IS_REQUIRED_PASS or name == "LOW_2Y_SHARPE") and res != "PASS":
            bad.append(f"{name}:{res}")
    for req_name in IS_REQUIRED_PASS:
        if req_name not in by_name:
            bad.append(f"{req_name}:MISSING")
    return len(bad) == 0, bad


def check_alpha_corr(alpha_id, max_wait=90):
    start = time.time()
    while time.time() - start < max_wait:
        r = req("GET", f"{BASE}/alphas/{alpha_id}/check")
        if r is None:
            time.sleep(4)
            continue
        if r.status_code == 200 and r.text and r.text.strip():
            try:
                data = r.json()
            except Exception:
                time.sleep(4)
                continue
            checks = data.get("is", {}).get("checks", [])
            if not checks:
                time.sleep(4)
                continue
            prod_corr = None
            self_corr = None
            prod_res = None
            self_res = None
            for c in checks:
                if c.get("name") == "PROD_CORRELATION":
                    prod_corr = c.get("value")
                    prod_res = c.get("result")
                elif c.get("name") == "SELF_CORRELATION":
                    self_corr = c.get("value")
                    self_res = c.get("result")
            if prod_res is not None or self_res is not None:
                return {
                    "prod_corr": prod_corr,
                    "prod_result": prod_res,
                    "self_corr": self_corr,
                    "self_result": self_res,
                }
        time.sleep(4)
    return None


def run_batch(batch_name, cands):
    payload = [mk_usa(expr, neut, decay) for _, expr, neut, decay in cands]
    r = req("POST", f"{BASE}/simulations", json=payload)
    if not r or r.status_code not in (200, 201):
        print(f"[{batch_name}] Failed to start:", r.status_code if r else None, r.text[:300] if r else "")
        return [], []

    loc = r.headers.get("Location")
    print(f"[{batch_name}] Started Multi-Sim: {loc}", flush=True)
    while True:
        sr = req("GET", loc)
        if not sr or sr.status_code != 200:
            time.sleep(5)
            continue
        d = sr.json()
        status = d.get("status")
        if status in ("COMPLETE", "ERROR", "WARNING"):
            print(f"[{batch_name}] Finished -> {status}", flush=True)
            break
        time.sleep(5)

    children = d.get("children", [])
    existing_winners = []
    if os.path.exists(WINNERS_PATH):
        try:
            existing_winners = json.load(open(WINNERS_PATH))
        except Exception:
            existing_winners = []
    seen_ids = {w["alpha_id"] for w in existing_winners}

    strict_pass = []
    for idx, cid in enumerate(children):
        name, expr, neut, decay = cands[idx]
        cr = req("GET", f"{BASE}/simulations/{cid}")
        if not cr or cr.status_code != 200:
            print(f"  MISS ({name}): child sim fetch failed", flush=True)
            continue
        cdata = cr.json()
        aid = cdata.get("alpha")
        if not aid:
            print(f"  ERR  ({name}): status={cdata.get('status')} msg={cdata.get('message')}", flush=True)
            continue
        ar = req("GET", f"{BASE}/alphas/{aid}")
        if not ar or ar.status_code != 200:
            print(f"  MISS {aid} ({name}): alpha fetch failed", flush=True)
            continue
        ad = ar.json()
        isd = ad.get("is", {})
        checks = isd.get("checks", [])
        sh = isd.get("sharpe")
        fit = isd.get("fitness")
        to = isd.get("turnover")
        ops = ad.get("regular", {}).get("operatorCount")
        ok, bad = is_strict_pass(checks, sh, fit, ops)
        if ok:
            print(f"  STRICT PASS {aid} ({name}): Sh={sh} Fit={fit} TO={to} Ops={ops} Neut={neut} Decay={decay}", flush=True)
            strict_pass.append({
                "alpha_id": aid,
                "name": name,
                "sharpe": sh,
                "fitness": fit,
                "turnover": to,
                "ops": ops,
                "neut": neut,
                "decay": decay,
                "expression": expr,
            })
        else:
            print(f"  MISS {aid} ({name}): Sh={sh} Fit={fit} TO={to} Ops={ops} bad={bad}", flush=True)

    new_winners = []
    for item in strict_pass:
        aid = item["alpha_id"]
        print(f"  Checking corr for {aid} ({item['name']})...", flush=True)
        corr = check_alpha_corr(aid, max_wait=90)
        if not corr:
            print(f"  CORR TIMEOUT {aid}", flush=True)
            continue
        item["prod_corr"] = corr["prod_corr"]
        item["prod_result"] = corr["prod_result"]
        item["self_corr"] = corr["self_corr"]
        item["self_result"] = corr["self_result"]
        print(f"  CORR {aid} ({item['name']}): PROD={corr['prod_corr']} ({corr['prod_result']}), SELF={corr['self_corr']} ({corr['self_result']})", flush=True)
        if corr["prod_corr"] is not None and corr["prod_corr"] < 0.70:
            new_winners.append(item)
            if aid not in seen_ids:
                existing_winners.append(item)
                seen_ids.add(aid)

    with open(WINNERS_PATH, "w") as f:
        json.dump(existing_winners, f, indent=2)
    print(f"[{batch_name}] Saved {len(new_winners)} new winners (<0.70). Total winners: {len(existing_winners)}", flush=True)
    return strict_pass, new_winners


if __name__ == "__main__":
    cands_b3 = [
        ("B3_1_2r9_sub_252", "signed_power(group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + group_rank(ts_zscore(img_feat1_pca6_us_day1, 252), subindustry) - 1.0, 2.0)", "SUBINDUSTRY", 10),
        ("B3_2_2r9_mul", "group_zscore(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, sector) * group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 10),
        ("B3_3_N1L_mul", "(group_rank(ts_rank(atm_call_option_delta_value, 63), industry) - 0.5) * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
        ("B3_4_N1L_gz_mul", "group_zscore(ts_rank(atm_call_option_delta_value, 63), industry) * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
        ("B3_5_N1L_sub_504", "group_rank(ts_zscore(atm_call_option_delta_value, 504), subindustry) + group_rank(ts_zscore(actual_earnings_last_quarter_medium_term, 504), subindustry)", "SUBINDUSTRY", 10),
        ("B3_6_N1L_tsdelta", "group_rank(ts_delta(atm_call_option_delta_value, 126), industry) + group_rank(ts_delta(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
        ("B3_7_unc_arh_ns_mdl", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + group_rank(ts_rank(mdl313_iai, 252), industry)", "INDUSTRY", 10),
        ("B3_8_unc_arh_ns_pol", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + group_rank(ts_rank(mean_polarity_assetutilization_summary, 252), industry)", "INDUSTRY", 10),
        ("B3_9_unc_img_ns_mdl", "group_rank(ts_rank(img_feat1_pca6_us_day1, 126), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + group_rank(ts_rank(mdl313_iai, 252), industry)", "INDUSTRY", 10),
        ("B3_10_unc_bpr_mdl_ns", "group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 252) + ts_rank(mdl313_iai, 252) - ts_rank(average_negative_sentiment_score_1, 60), subindustry)", "SUBINDUSTRY", 10),
    ]
    run_batch("Batch3", cands_b3)
