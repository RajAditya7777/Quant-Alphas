import json
import os
import time
import requests

TOKEN_PATH = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
WINNERS_PATH = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/reduced_corr_winners.json"
BASE = "https://api.worldquantbrain.com"

token = open(TOKEN_PATH).read().strip()
sess = requests.Session()
sess.headers.update({
    "Authorization": f"Bearer {token}",
    "Cookie": f"t={token}",
    "Content-Type": "application/json",
    "Origin": "https://platform.worldquantbrain.com",
    "Referer": "https://platform.worldquantbrain.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
})


def req(method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for attempt in range(8):
        try:
            r = sess.request(method, url, **kwargs)
            if r.status_code == 429:
                wait = float(r.headers.get("Retry-After", 4)) + 0.5
                time.sleep(wait)
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3 + attempt)
                continue
            return r
        except Exception:
            time.sleep(2 + attempt)
    return None


def mk_usa(regular, neut="INDUSTRY", decay=10):
    return {
        "type": "REGULAR",
        "settings": {
            "instrumentType": "EQUITY",
            "region": "USA",
            "universe": "TOP3000",
            "delay": 1,
            "decay": decay,
            "neutralization": neut,
            "truncation": 0.08,
            "pasteurization": "ON",
            "unitHandling": "VERIFY",
            "nanHandling": "ON",
            "language": "FASTEXPR",
            "visualization": False,
        },
        "regular": regular,
    }


def check_alpha_corr(alpha_id, max_wait=90):
    start = time.time()
    while time.time() - start < max_wait:
        r = req("GET", f"{BASE}/alphas/{alpha_id}/check")
        if r is None:
            time.sleep(4)
            continue
        if r.status_code == 200:
            if not r.text or not r.text.strip():
                time.sleep(4)
                continue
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
            if prod_corr is not None or self_corr is not None:
                return {
                    "prod_corr": prod_corr,
                    "prod_result": prod_res,
                    "self_corr": self_corr,
                    "self_result": self_res,
                    "all_checks": checks,
                }
            time.sleep(4)
        else:
            time.sleep(4)
    return None


def run_batch(batch_name, cands):
    payload = [mk_usa(expr, neut, decay) for _, expr, neut, decay in cands]
    r = req("POST", f"{BASE}/simulations", json=payload)
    if not r or r.status_code not in (200, 201):
        print(f"[{batch_name}] Failed to start:", r.status_code if r else None, r.text[:300] if r else "")
        return []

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
        bad = [f"{c.get('name')}:{c.get('result')}" for c in checks if c.get("result") in ("FAIL", "WARNING")]
        sh = isd.get("sharpe")
        fit = isd.get("fitness")
        to = isd.get("turnover")
        ops = ad.get("regular", {}).get("operatorCount")
        if not bad and ops is not None and ops <= 8 and sh and sh >= 1.58 and fit and fit >= 1.0:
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
    cands_b1 = [
        ("V1_2r9_mkt_252", "group_rank(ts_zscore(avg_first_biasfree_price_target_estimate / close, 252), sector) + group_rank(ts_zscore(img_feat1_pca6_us_day1, 252), sector)", "MARKET", 10),
        ("V2_2r9_none_504", "group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, 504), sector) + group_rank(ts_rank(img_feat1_pca6_us_day1, 252), sector)", "NONE", 10),
        ("V3_3q1_un_mdl313", "group_rank(ts_rank(img_feat1_pca6_us_day1, 126), industry) + group_rank(ts_rank(mdl313_iai, 252), industry)", "INDUSTRY", 10),
        ("V4_3q1_un_asc", "group_rank(ts_rank(img_feat1_pca6_us_day1, 126), industry) + group_rank(ts_rank(avg_similarity_ascending_channel, 252), industry)", "INDUSTRY", 10),
        ("V5_N1L_un_neg_sent", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 126), industry)", "INDUSTRY", 10),
        ("V6_N1L_un_pol", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), industry) + group_rank(ts_rank(mean_polarity_assetutilization_summary, 252), industry)", "INDUSTRY", 10),
        ("V7_N1L_mkt_252", "group_rank(ts_zscore(atm_call_option_delta_value, 252), industry) + group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), industry)", "MARKET", 10),
        ("V8_A1e_un_fnd23", "group_rank(ts_rank(overall_sentiment_score, 252), industry) + group_rank(ts_rank(fnd23_ve, 252), industry)", "INDUSTRY", 10),
        ("V9_rK9_un_anl44", "group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 252), subindustry) - group_rank(ts_rank(vec_avg(anl44_best_pe_ratio), 252), subindustry)", "SUBINDUSTRY", 10),
        ("V10_N1L_tw_vol", "trade_when(rank(ts_std_dev(returns, 20)) < 0.65, ts_rank(atm_call_option_delta_value, 126) + ts_rank(actual_earnings_last_quarter_medium_term, 252), -1)", "INDUSTRY", 10),
    ]
    run_batch("Batch1", cands_b1)
