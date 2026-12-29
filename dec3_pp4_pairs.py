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

# 30 2-field Single-Dataset ASI PowerPool candidates (<= 4 fields, <= 8 ops)
cands = [
    # Batch 1: chart_cnn_alpha pairs (with ts_delta / ts_rank so orthogonal to 78GMbeMx!)
    ("PP4P_CNN_eq6_lp3_d10", "trade_when(rank(adv20) > 0.38, group_rank(ts_delta(imgfeat_asi_eqstar6f3d1, 10), industry) + group_rank(imgfeat_asi_leapstar3f3d1, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_eq6_lp3_d20", "trade_when(rank(adv20) > 0.38, group_rank(ts_delta(imgfeat_asi_eqstar6f3d1, 20), industry) + group_rank(imgfeat_asi_leapstar3f3d1, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_eq6_lp3_r60", "trade_when(rank(adv20) > 0.38, group_rank(ts_rank(imgfeat_asi_eqstar6f3d1, 60), industry) + group_rank(imgfeat_asi_leapstar3f3d1, industry), -1)", "COUNTRY", 6),
    ("PP4P_CNN_eq6_q2_50", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_eqstar6f3d1, industry) + group_rank(cnn_confidence_score0_q2_50d_equity2b2, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_eq6_q2_60", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_eqstar6f3d1, industry) + group_rank(cnn_confidence_score0_q2_60d_equity2b2, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_lp4_q2_60", "trade_when(rank(adv20) > 0.38, group_rank(asi_feature2_leapstar4b1d1_img, industry) + group_rank(cnn_confidence_score0_q2_60d_equity2b2, industry), -1)", "COUNTRY", 6),
    ("PP4P_CNN_eq6_eq4_d4", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_eqstar6f3d1, industry) + group_rank(imgfeat_asi_eqstar4f2d1, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_eq6_eq4_sub", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_eqstar6f3d1, subindustry) + group_rank(imgfeat_asi_eqstar4f2d1, subindustry), -1)", "COUNTRY", 6),
    ("PP4P_CNN_lp6_lp3_d4", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_leapstar6f2d1, industry) + group_rank(imgfeat_asi_leapstar3f3d1, industry), -1)", "COUNTRY", 4),
    ("PP4P_CNN_lp6_lp3_d6", "trade_when(rank(adv20) > 0.38, group_rank(imgfeat_asi_leapstar6f2d1, subindustry) + group_rank(imgfeat_asi_leapstar3f3d1, subindustry), -1)", "COUNTRY", 6),

    # Batch 2: global_seasonal_model & analyst_revision_horizons pairs
    ("PP4P_GSM_rq5_p4_ind", "trade_when(rank(adv20) > 0.40, group_rank(analyst_120d_return_quantile5, industry) + group_rank(analyst_120d_5bucket_prob_label_4, industry), -1)", "COUNTRY", 4),
    ("PP4P_GSM_rq5_c4_ind", "trade_when(rank(adv20) > 0.40, group_rank(analyst_120d_return_quantile5, industry) + group_rank(analyst_120d_5bucket_confidence_score_4, industry), -1)", "COUNTRY", 4),
    ("PP4P_GSM_rq5_p4_z", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(analyst_120d_return_quantile5, 20), industry) + group_rank(analyst_120d_5bucket_prob_label_4, industry), -1)", "COUNTRY", 6),
    ("PP4P_GSM_rq5_p4_sub", "trade_when(rank(adv20) > 0.40, group_rank(analyst_120d_return_quantile5, subindustry) + group_rank(analyst_120d_5bucket_prob_label_4, subindustry), -1)", "COUNTRY", 6),
    ("PP4P_ARH_m_s_ind", "trade_when(rank(adv20) > 0.40, group_rank(actual_earnings_last_quarter_medium_term, industry) + group_rank(actual_earnings_last_quarter_short_term, industry), -1)", "COUNTRY", 6),
    ("PP4P_ARH_m_l_ind", "trade_when(rank(adv20) > 0.40, group_rank(actual_earnings_last_quarter_medium_term, industry) + group_rank(actual_earnings_last_quarter_long_term, industry), -1)", "COUNTRY", 6),
    ("PP4P_ARH_m_s_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 60), industry) + group_rank(actual_earnings_last_quarter_short_term, industry), -1)", "COUNTRY", 6),
    ("PP4P_ARH_m_s_sub", "trade_when(rank(adv20) > 0.40, group_rank(actual_earnings_last_quarter_medium_term, subindustry) + group_rank(actual_earnings_last_quarter_short_term, subindustry), -1)", "COUNTRY", 6),
    ("PP4P_ARH_m_s_d4", "trade_when(rank(adv20) > 0.40, group_rank(actual_earnings_last_quarter_medium_term, industry) + group_rank(actual_earnings_last_quarter_short_term, industry), -1)", "INDUSTRY", 6),
    ("PP4P_GSM_rq5_p4_i6", "trade_when(rank(adv20) > 0.40, group_rank(analyst_120d_return_quantile5, industry) + group_rank(analyst_120d_5bucket_prob_label_4, industry), -1)", "INDUSTRY", 6),

    # Batch 3: analyst4 (<= 8 ops, <= 4 fields)
    ("PP4P_ANL4_d60_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl4_afv4_eps_mean, 60) / (close + 0.0001), industry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_d60_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl4_afv4_eps_mean, 60) / (close + 0.0001), subindustry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_d60_i6", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl4_afv4_eps_mean, 60) / (close + 0.0001), industry), -1)", "INDUSTRY", 6),
    ("PP4P_ANL4_d20_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(anl4_afv4_eps_mean, 20) / (close + 0.0001), industry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_z60_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(anl4_afv4_eps_mean / (close + 0.0001), 60), industry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_r126_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(anl4_afv4_eps_mean / (close + 0.0001), 126), industry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_bf60_ind", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(ts_backfill(anl4_afv4_eps_mean, 60), 60), industry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_bf60_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(ts_backfill(anl4_afv4_eps_mean, 60), 60), subindustry), -1)", "COUNTRY", 6),
    ("PP4P_ANL4_bf60_i6", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(ts_backfill(anl4_afv4_eps_mean, 60), 60), industry), -1)", "INDUSTRY", 6),
    ("PP4P_ANL4_bf_r126", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(ts_backfill(anl4_afv4_eps_mean, 60), 126), industry), -1)", "COUNTRY", 6),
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

with open("dec3_pp4_pairs_passing.json", "w") as f:
    json.dump(passing, f, indent=2)
print(f"Done. Total passing: {len(passing)}", flush=True)
