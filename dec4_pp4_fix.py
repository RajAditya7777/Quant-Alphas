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

def mk_asi(regular, neut="COUNTRY", decay=4):
    return {
        "type": "REGULAR",
        "settings": {
            "instrumentType": "EQUITY",
            "region": "ASI",
            "universe": "MINVOL1M",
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

# Fix investability/ladder on intraday_pv_feats (Sh=3.25) and robust universe on DL60 (Sh=3.81)
cands = [
    ("PP4F_IPV_a55_ind", "trade_when(rank(adv20) > 0.55, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 6),
    ("PP4F_IPV_a65_ind", "trade_when(rank(adv20) > 0.65, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 6),
    ("PP4F_IPV_a60_i_n", "trade_when(rank(adv20) > 0.60, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), industry), -1)", "INDUSTRY", 6),
    ("PP4F_IPV_a60_r60", "trade_when(rank(adv20) > 0.60, -group_rank(ts_rank((close - ask_price_30m_pre_close_2) / (close + 0.0001), 60), industry), -1)", "INDUSTRY", 6),
    ("PP4F_IPV_a60_sec", "trade_when(rank(adv20) > 0.60, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), sector), -1)", "SECTOR", 6),
    ("PP4F_DL60_i_z60", "trade_when(rank(adv20) > 0.50, group_rank(ts_zscore(probability_label2_3quantile_60day_ohlcv, 60), industry), -1)", "INDUSTRY", 6),
    ("PP4F_DL60_i_r126", "trade_when(rank(adv20) > 0.50, group_rank(ts_rank(probability_label2_3quantile_60day_ohlcv, 126), industry), -1)", "INDUSTRY", 6),
    ("PP4F_DL60_s_r126", "trade_when(rank(adv20) > 0.50, group_rank(ts_rank(probability_label2_3quantile_60day_ohlcv, 126), sector), -1)", "SECTOR", 6),
    ("PP4F_DL60_c_r126", "trade_when(rank(adv20) > 0.55, group_rank(ts_rank(probability_label2_3quantile_60day_ohlcv, 126), industry), -1)", "COUNTRY", 6),
    ("PP4F_CNN_m4_a60", "trade_when(rank(adv20) > 0.60, group_rank(ts_rank(img_feat2_malta_star1b1_asi_d1, 60), industry), -1)", "INDUSTRY", 6),
]

r = req("POST", f"{BASE}/simulations", json=[mk_asi(e, n, d) for _, e, n, d in cands])
loc = r.headers.get("Location")
print("Started dec4_pp4_fix:", loc, flush=True)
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
        with open("dec4_pp4_fix_passing.json", "w") as f:
            json.dump(passing, f, indent=2)
        break
    time.sleep(5)
