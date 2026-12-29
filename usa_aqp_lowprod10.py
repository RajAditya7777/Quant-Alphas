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

def mk_usa(regular, neut="SECTOR", decay=8):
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

# Non-linear / multiplicative / trade_when / SECTOR / MARKET transforms for < 0.60 ProdCorr!
cands = [
    ("LP1_tw_bf_cnn_sec", "trade_when(rank(adv20) > 0.45, group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), sector) + group_rank(img_feat1_pca6_us_day1, sector), -1)", "SECTOR", 8),
    ("LP2_tw_bf_esm_sec", "trade_when(rank(adv20) > 0.45, group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), sector) + group_rank(overall_sentiment_score, sector), -1)", "SECTOR", 8),
    ("LP3_tw_dl5_cnn_sec", "trade_when(rank(adv20) > 0.45, group_rank(ts_delta(probability_label2_3quantile_5day_ohlcv, 5), sector) + group_rank(img_feat1_pca6_us_day1, sector), -1)", "SECTOR", 8),
    ("LP4_mul_bf_cnn_mkt", "group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), sector) * group_rank(ts_rank(img_feat1_pca6_us_day1, 60), sector)", "MARKET", 8),
    ("LP5_mul_aff_cnn_sec", "group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), sector) * group_rank(ts_rank(img_feat1_pca6_us_day1, 60), sector)", "SECTOR", 8),
    ("LP6_tw_vol_bf_cnn", "trade_when(rank(ts_std_dev(returns, 20)) < 0.70, 0.5 * group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), subindustry) + 0.5 * group_rank(ts_rank(img_feat1_pca6_us_day1, 60), subindustry), -1)", "SUBINDUSTRY", 8),
    ("LP7_tw_vol_dl5_bf", "trade_when(rank(ts_std_dev(returns, 20)) < 0.70, 0.5 * group_rank(ts_delta(probability_label2_3quantile_5day_ohlcv, 5), industry) + 0.5 * group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), industry), -1)", "INDUSTRY", 10),
    ("LP8_gz_bf_aff_esm", "0.40 * group_zscore(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), sector) + 0.35 * group_zscore(ts_rank(vec_avg(accounting_forensics_factor), 126), sector) + 0.25 * group_zscore(ts_rank(overall_sentiment_score, 126), sector)", "SECTOR", 8),
    ("LP9_gz_bf_dl5_cnn", "0.40 * group_zscore(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), 126), sector) + 0.30 * group_zscore(ts_delta(probability_label2_3quantile_5day_ohlcv, 5), sector) + 0.30 * group_zscore(ts_rank(img_feat1_pca6_us_day1, 60), sector)", "SECTOR", 10),
    ("LP10_sp_bf_cnn_sec", "signed_power(group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 60) / (close + 0.0001), sector) + group_rank(img_feat1_pca6_us_day1, sector) - 1.0, 2.0)", "SECTOR", 8),
]

r = req("POST", f"{BASE}/simulations", json=[mk_usa(e, n, d) for _, e, n, d in cands])
if not r or r.status_code not in (200, 201):
    print("Failed:", r.status_code if r else None, r.text[:200] if r else "")
    raise SystemExit(1)

loc = r.headers.get("Location")
print("Started USA AQP lowprod10:", loc, flush=True)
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
        with open("usa_aqp_lowprod10_results.json", "w") as f:
            json.dump(passing, f, indent=2)
        break
    time.sleep(5)
