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

# 30 non-dl_riskfree_returns Single-Dataset ASI PowerPool candidates (<= 4 fields, <= 8 ops)
cands = [
    # Batch 1: chart_cnn_alpha (new cnn_confidence + eqstar6f3d1 with ts_rank/ts_delta)
    ("PP4_CNN_q2_50_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(cnn_confidence_score0_q2_50d_equity2b2, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_q2_50_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(cnn_confidence_score0_q2_50d_equity2b2, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_q2_60_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(cnn_confidence_score0_q2_60d_equity2b2, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_q2_60_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(cnn_confidence_score0_q2_60d_equity2b2, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_q3_60_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(cnn_confidence_score0_q3_60d_equity2b2, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_q3_60_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(cnn_confidence_score0_q3_60d_equity2b2, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_eq6f3_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(imgfeat_asi_eqstar6f3d1, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_eq6f3_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(imgfeat_asi_eqstar6f3d1, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_eq6f3_z20", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(imgfeat_asi_eqstar6f3d1, 20), industry), -1)", "COUNTRY", 4),
    ("PP4_CNN_lp4_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(asi_feature2_leapstar4b1d1_img, 10), industry), -1)", "COUNTRY", 4),

    # Batch 2: global_seasonal_model
    ("PP4_GSM_rq5_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(analyst_120d_return_quantile5, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_rq5_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(analyst_120d_return_quantile5, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_rq5_z20", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(analyst_120d_return_quantile5, 20), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_p4_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(analyst_120d_5bucket_prob_label_4, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_p4_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(analyst_120d_5bucket_prob_label_4, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_p4_z20", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(analyst_120d_5bucket_prob_label_4, 20), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_c4_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(analyst_120d_5bucket_confidence_score_4, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_c4_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(analyst_120d_5bucket_confidence_score_4, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_GSM_rq5_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(analyst_120d_return_quantile5, 5), subindustry), -1)", "COUNTRY", 4),
    ("PP4_GSM_p4_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(analyst_120d_5bucket_prob_label_4, 5), subindustry), -1)", "COUNTRY", 4),

    # Batch 3: ai_equity_alpha + mmp_nlp_sentiment + analyst_revision_horizons
    ("PP4_AI_aff_r126", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), industry), -1)", "COUNTRY", 6),
    ("PP4_AI_aff_d20", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(vec_avg(accounting_forensics_factor), 20), industry), -1)", "COUNTRY", 6),
    ("PP4_AI_aff_z60", "trade_when(rank(adv20) > 0.40, group_rank(ts_zscore(vec_avg(accounting_forensics_factor), 60), industry), -1)", "COUNTRY", 6),
    ("PP4_AI_aff_sub", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(vec_avg(accounting_forensics_factor), 126), subindustry), -1)", "COUNTRY", 6),
    ("PP4_NLP_bear_r60", "trade_when(rank(adv20) > 0.40, -group_rank(ts_rank(average_bearish_mention_score, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_NLP_bear_d10", "trade_when(rank(adv20) > 0.40, -group_rank(ts_delta(average_bearish_mention_score, 10), industry), -1)", "COUNTRY", 4),
    ("PP4_NLP_chat_r60", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(average_chatting_topic_score, 60), industry), -1)", "COUNTRY", 4),
    ("PP4_ARH_med_r126", "trade_when(rank(adv20) > 0.40, group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry), -1)", "COUNTRY", 6),
    ("PP4_ARH_med_d20", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(actual_earnings_last_quarter_medium_term, 20), industry), -1)", "COUNTRY", 6),
    ("PP4_ARH_shrt_d10", "trade_when(rank(adv20) > 0.40, group_rank(ts_delta(actual_earnings_last_quarter_short_term, 10), industry), -1)", "COUNTRY", 6),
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
                elif sh and sh >= 1.3:
                    print(f"MISS {aid} ({batch[idx][0]}): Sh={sh} Fit={fit} fails={fails}", flush=True)
            break
        time.sleep(5)

with open("dec3_pp4_passing.json", "w") as f:
    json.dump(passing, f, indent=2)
print(f"Done. Total passing: {len(passing)}", flush=True)
