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

# ZERO dl_riskfree_returns! Pure ultra-uncrowded datasets with ts_backfill to fix LOW_SUB_UNIVERSE_SHARPE!
cands = [
    ("U60_1_fn_bfkpi_aff", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.30 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), industry)", "INDUSTRY", 10),
    ("U60_2_fn_bfkpi_aff_s", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), subindustry) + 0.30 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), subindustry)", "SUBINDUSTRY", 10),
    ("U60_3_fn_m313_aff", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.30 * group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), industry)", "INDUSTRY", 10),
    ("U60_4_fn_m313_aff_s", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), subindustry) + 0.30 * group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), subindustry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), subindustry)", "SUBINDUSTRY", 10),
    ("U60_5_fn_bfkpi_m313", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) + 0.25 * group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry)", "INDUSTRY", 10),
    ("U60_6_fn_bfkpi_m313_s", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), subindustry) + 0.35 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry) + 0.25 * group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), subindustry)", "SUBINDUSTRY", 10),
    ("U60_7_fn_bfyoy_aff", "-0.40 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.30 * group_rank(ts_rank(ts_backfill(vec_avg(analyst_yoy_change_percent), 60), 126), industry) + 0.30 * group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), industry)", "INDUSTRY", 10),
    ("U60_8_fn_bfkpi_esm", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) + 0.30 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
    ("U60_9_fn_m313_esm", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry) + 0.30 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
    ("U60_10_fn_bfkpi_a82", "-0.35 * group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + 0.35 * group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) + 0.30 * group_rank(ts_rank(anl82_delta_ebtq_q1_predict, 60), industry)", "INDUSTRY", 10),
]

r = req("POST", f"{BASE}/simulations", json=[mk_usa(e, n, d) for _, e, n, d in cands])
if not r or r.status_code not in (200, 201):
    print("Failed:", r.status_code if r else None, r.text[:200] if r else "")
    raise SystemExit(1)

loc = r.headers.get("Location")
print("Started USA AQP under60:", loc, flush=True)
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
        with open("usa_aqp_under60_results.json", "w") as f:
            json.dump(passing, f, indent=2)
        break
    time.sleep(5)
