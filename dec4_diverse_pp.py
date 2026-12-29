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

# 30 diverse Single-Dataset ASI PowerPool candidates (<= 4 fields, <= 8 ops)
cands = [
    # Batch 1: intraday_pv_feats (completely orthogonal to DL & CNN!)
    ("D4_IPV_pre30_ind", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 4),
    ("D4_IPV_pre30_sub", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), subindustry), -1)", "COUNTRY", 4),
    ("D4_IPV_post30_ind", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((ask_price_30m_post_open - close) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 4),
    ("D4_IPV_post60_ind", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((ask_price_60m_post_open - close) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 4),
    ("D4_IPV_pre60_ind", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((close - ask_price_60m_pre_close_2) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 4),
    ("D4_IPV_pre30_r60", "trade_when(rank(adv20) > 0.40, -group_rank(ts_rank((close - ask_price_30m_pre_close_2) / (close + 0.0001), 60), industry), -1)", "COUNTRY", 6),
    ("D4_IPV_pre30_d5", "trade_when(rank(adv20) > 0.40, -group_rank(ts_delta((close - ask_price_30m_pre_close_2) / (close + 0.0001), 5), industry), -1)", "COUNTRY", 4),
    ("D4_IPV_post30_r60", "trade_when(rank(adv20) > 0.40, -group_rank(ts_rank((ask_price_30m_post_open - close) / (close + 0.0001), 60), industry), -1)", "COUNTRY", 6),
    ("D4_IPV_pre30_sec", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((close - ask_price_30m_pre_close_2) / (close + 0.0001), 20), sector), -1)", "COUNTRY", 4),
    ("D4_IPV_first_ind", "trade_when(rank(adv20) > 0.40, -group_rank(ts_zscore((ask_price_first_interval - close) / (close + 0.0001), 20), industry), -1)", "COUNTRY", 4),

    # Batch 2: fundamental6 + analyst15 + analyst69 (with COUNTRY/INDUSTRY neut)
    ("D4_FND_cfo_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(cashflow_op / (assets + 0.0001), 252), industry), -1)", "COUNTRY", 6),
    ("D4_FND_cfo_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(cashflow_op / (assets + 0.0001), 252), subindustry), -1)", "COUNTRY", 6),
    ("D4_FND_ebit_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(ebitda / (assets + 0.0001), 252), industry), -1)", "COUNTRY", 6),
    ("D4_FND_sal_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(sales / (assets + 0.0001), 252), industry), -1)", "COUNTRY", 6),
    ("D4_A15_1m_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(anl15_bps_gr_12_m_1m_chg, 60), industry), -1)", "COUNTRY", 6),
    ("D4_A15_3m_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(anl15_bps_gr_12_m_3m_chg, 60), industry), -1)", "COUNTRY", 6),
    ("D4_A69_cur_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl69_aeps_best_eeps_cur_yr, 60) / (close + 0.0001), industry), -1)", "COUNTRY", 6),
    ("D4_A69_cur_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl69_aeps_best_eeps_cur_yr, 60) / (close + 0.0001), subindustry), -1)", "COUNTRY", 6),
    ("D4_CONT_rec_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(ascending_channel_similarity_recent, 20), industry), -1)", "COUNTRY", 6),
    ("D4_CONT_mid_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(ascending_channel_similarity_middle, 20), industry), -1)", "COUNTRY", 6),

    # Batch 3: dl_riskfree_returns 60day & 20day long-window + chart_cnn_alpha malta_star
    ("D4_DL60_z60_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(probability_label2_3quantile_60day_ohlcv, 60), industry), -1)", "COUNTRY", 6),
    ("D4_DL60_d20_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(probability_label2_3quantile_60day_ohlcv, 20), industry), -1)", "COUNTRY", 6),
    ("D4_DL60_r126_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(probability_label2_3quantile_60day_ohlcv, 126), industry), -1)", "COUNTRY", 6),
    ("D4_DL60_r60_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(probability_label2_3quantile_60day_ohlcv, 60), subindustry), -1)", "COUNTRY", 6),
    ("D4_CNN_m4_r60_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(img_feat1_malta_star4_asi_d1, 60), industry), -1)", "COUNTRY", 6),
    ("D4_CNN_m4_d10_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(img_feat1_malta_star4_asi_d1, 10), industry), -1)", "COUNTRY", 6),
    ("D4_CNN_m1b1_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(img_feat2_malta_star1b1_asi_d1, 60), industry), -1)", "COUNTRY", 6),
    ("D4_CNN_m1b1_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(img_feat2_malta_star1b1_asi_d1, 10), industry), -1)", "COUNTRY", 6),
    ("D4_CNN_lp6_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(imgfeat_asi_leapstar6f2d1, 60), industry), -1)", "COUNTRY", 6),
    ("D4_CNN_lp6_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(imgfeat_asi_leapstar6f2d1, 10), industry), -1)", "COUNTRY", 6),
]

locs = []
for i in range(0, len(cands), 10):
    batch = cands[i:i+10]
    r = req("POST", f"{BASE}/simulations", json=[mk_asi(e, n, d) for _, e, n, d in batch])
    if r and r.status_code in (200, 201):
        loc = r.headers.get("Location")
        locs.append((loc, batch))
        print(f"Started Batch {len(locs)}: {loc.split('/')[-1]}", flush=True)
    else:
        print(f"Failed start {i}: {r.status_code if r else None}", flush=True)

passing = []
for loc, batch in locs:
    while True:
        d = req("GET", loc).json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "WARNING"):
            print(f"Finished {loc.split('/')[-1]} -> {st}", flush=True)
            for idx, cid in enumerate(d.get("children", [])):
                aid = req("GET", f"{BASE}/simulations/{cid}").json().get("alpha")
                if not aid: continue
                ar = req("GET", f"{BASE}/alphas/{aid}").json()
                isd = ar.get("is", {})
                fails = [c.get("name") for c in isd.get("checks", []) if c.get("result") == "FAIL"]
                sh, fit, ops = isd.get("sharpe"), isd.get("fitness"), isd.get("operatorCount")
                if not fails and sh and sh >= 1.58 and fit and fit >= 1.0 and (ops is None or ops <= 8):
                    print(f"PASS {aid} ({batch[idx][0]}): Sh={sh} Fit={fit} Ops={ops}", flush=True)
                    passing.append({"aid": aid, "name": batch[idx][0], "sh": sh, "fit": fit, "ops": ops})
                elif sh and sh >= 1.4:
                    print(f"MISS {aid} ({batch[idx][0]}): Sh={sh} Fit={fit} fails={fails}", flush=True)
            break
        time.sleep(5)

with open("dec4_diverse_pp_passing.json", "w") as f:
    json.dump(passing, f, indent=2)
print(f"Done. Total passing: {len(passing)}", flush=True)
