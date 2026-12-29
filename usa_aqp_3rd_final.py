import requests, time, json

token = open("brain_token.txt").read().strip()
sess = requests.Session()
sess.headers.update({
    "Authorization": f"Bearer {token}",
    "Cookie": f"t={token}",
    "Content-Type": "application/json",
    "Origin": "https://platform.worldquantbrain.com",
    "Referer": "https://platform.worldquantbrain.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
})
BASE = "https://api.worldquantbrain.com"

def req(method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for _ in range(6):
        try:
            r = sess.request(method, url, **kwargs)
            if r.status_code == 429:
                time.sleep(float(r.headers.get("Retry-After", 4)) + 0.5)
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3)
                continue
            return r
        except Exception:
            time.sleep(2)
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

# Disjoint from 1YOeYJ5m (no kpi, no dDL5) and d59r8nxY (no dDL5, no CFO, no AFS)
cands = [
    ("U3F_1_fn_opt_zdl20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), industry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), industry)", "INDUSTRY", 10),
    ("U3F_2_fn_opt_zdl20_s", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), subindustry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), subindustry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), subindustry)", "SUBINDUSTRY", 10),
    ("U3F_3_fn_arh_zdl20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), industry)", "INDUSTRY", 10),
    ("U3F_4_fn_bf_zdl20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), industry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), industry)", "INDUSTRY", 10),
    ("U3F_5_fn_cnn_zdl20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(img_feat1_pca6_us_day1, 60), industry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), industry)", "INDUSTRY", 10),
    ("U3F_6_fn_a82_zdl20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(anl82_delta_ebtq_q1_predict, 60), industry) + 0.30 * group_rank(ts_zscore(probability_label2_3quantile_20day_ohlcv, 20), industry)", "INDUSTRY", 10),
    ("U3F_7_fn_opt_per", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), industry) + 0.30 * group_rank(ts_zscore(vec_avg(projected_excess_return), 20), industry)", "INDUSTRY", 10),
    ("U3F_8_fn_opt_aff", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), industry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), industry)", "INDUSTRY", 10),
    ("U3F_9_fn_opt_esm", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), industry) + 0.25 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
    ("U3F_10_fn_opt_d20", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(atm_call_option_delta_value, 60), industry) + 0.30 * group_rank(ts_delta(probability_label2_3quantile_20day_ohlcv, 10), industry)", "INDUSTRY", 10),
]

r = req("POST", f"{BASE}/simulations", json=[mk_usa(e, n, d) for _, e, n, d in cands])
if not r or r.status_code not in (200, 201):
    print("Failed:", r.status_code if r else None, r.text[:200] if r else "")
    raise SystemExit(1)

loc = r.headers.get("Location")
print("Started USA AQP 3rd final:", loc, flush=True)
while True:
    d = req("GET", loc).json()
    if d.get("status") in ("COMPLETE", "ERROR", "WARNING"):
        print("Done ->", d.get("status"), flush=True)
        passing = []
        for idx, cid in enumerate(d.get("children", [])):
            aid = req("GET", f"{BASE}/simulations/{cid}").json().get("alpha")
            if not aid: continue
            ar = req("GET", f"{BASE}/alphas/{aid}").json()
            isd = ar.get("is", {})
            fails = [c.get("name") for c in isd.get("checks", []) if c.get("result") == "FAIL"]
            sh, fit = isd.get("sharpe"), isd.get("fitness")
            if not fails and sh and sh >= 1.58 and fit and fit >= 1.0:
                print(f"PASS {aid} ({cands[idx][0]}): Sh={sh} Fit={fit}", flush=True)
                passing.append({"aid": aid, "name": cands[idx][0], "sh": sh, "fit": fit})
            else:
                print(f"MISS {aid} ({cands[idx][0]}): Sh={sh} Fit={fit} fails={fails}", flush=True)
        with open("usa_aqp_3rd_final_results.json", "w") as f:
            json.dump(passing, f, indent=2)
        break
    time.sleep(5)
