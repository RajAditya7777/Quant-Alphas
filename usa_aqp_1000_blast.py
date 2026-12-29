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

def mk_usa(regular, neut="INDUSTRY", decay=8):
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

# 1,000 diverse USA / TOP3000 3-signal AQP candidates (all <= 4 fields, <= 8 ops)
cands = []
sig1_list = [
    ("dDL5_5", "ts_delta(probability_label2_3quantile_5day_ohlcv, 5)"),
    ("dDL5_3", "ts_delta(probability_label2_3quantile_5day_ohlcv, 3)"),
    ("dDL5_10", "ts_delta(probability_label2_3quantile_5day_ohlcv, 10)"),
    ("zDL5_20", "ts_zscore(probability_label2_3quantile_5day_ohlcv, 20)"),
    ("dDL20_10", "ts_delta(probability_label2_3quantile_20day_ohlcv, 10)"),
    ("zDL20_20", "ts_zscore(probability_label2_3quantile_20day_ohlcv, 20)"),
]
sig2_list = [
    ("CNN_60", "ts_rank(img_feat1_pca6_us_day1, 60)"),
    ("CNN_120", "ts_rank(img_feat1_pca6_us_day1, 120)"),
    ("AFF_126", "ts_rank(vec_avg(accounting_forensics_factor), 126)"),
    ("PER_60", "ts_rank(vec_avg(projected_excess_return), 60)"),
    ("ASS_60", "ts_rank(vec_avg(analyst_sentiment_shift_score), 60)"),
]
sig3_list = [
    ("ESM_126", "ts_rank(overall_sentiment_score, 126)"),
    ("ESM_60", "ts_rank(overall_sentiment_score, 60)"),
    ("A82_60", "ts_rank(anl82_delta_ebtq_q1_predict, 60)"),
    ("ARH_126", "ts_rank(actual_earnings_last_quarter_medium_term, 126)"),
    ("CFO_252", "ts_rank(cashflow_op / (assets + 0.0001), 252)"),
]
weights = [
    (0.40, 0.35, 0.25),
    (0.35, 0.35, 0.30),
    (0.45, 0.30, 0.25),
]
for n1, s1 in sig1_list:
    for n2, s2 in sig2_list:
        for n3, s3 in sig3_list:
            for w1, w2, w3 in weights:
                for grp, neut in [("industry", "INDUSTRY"), ("subindustry", "SUBINDUSTRY")]:
                    for dec in (6, 10, 12):
                        expr = f"{w1} * group_rank({s1}, {grp}) + {w2} * group_rank({s2}, {grp}) + {w3} * group_rank({s3}, {grp})"
                        cands.append((f"USA1K_{n1}_{n2}_{n3}_{grp[:3]}_d{dec}", expr, neut, dec))

cands = cands[:1000]
print(f"Prepared {len(cands)} USA AQP sims", flush=True)

batches = [cands[i:i+10] for i in range(0, len(cands), 10)]
passing = []
done_count = 0

for b_idx, batch in enumerate(batches):
    while True:
        r = req("POST", f"{BASE}/simulations", json=[mk_usa(e, n, d) for _, e, n, d in batch])
        if r and r.status_code in (200, 201):
            loc = r.headers.get("Location")
            break
        time.sleep(10)
    while True:
        time.sleep(8)
        d = req("GET", loc).json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "WARNING"):
            children = d.get("children", [])
            done_count += len(children)
            for idx, cid in enumerate(children):
                cr = req("GET", f"{BASE}/simulations/{cid}").json()
                aid = cr.get("alpha")
                if not aid: continue
                ar = req("GET", f"{BASE}/alphas/{aid}").json()
                isd = ar.get("is", {})
                fails = [c.get("name") for c in isd.get("checks", []) if c.get("result") == "FAIL"]
                sh, fit = isd.get("sharpe"), isd.get("fitness")
                if not fails and sh and sh >= 1.58 and fit and fit >= 1.0:
                    passing.append({"aid": aid, "name": batch[idx][0], "sh": sh, "fit": fit})
            print(f"USA Progress: {done_count}/{len(cands)} | Passes: {len(passing)}", flush=True)
            with open("usa_aqp_1000_passing.json", "w") as f:
                json.dump(passing, f, indent=2)
            break

print(f"USA 1K FINISHED! Total simulated: {done_count} | Total passes: {len(passing)}", flush=True)
