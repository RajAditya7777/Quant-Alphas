import json
import os
import time
from reduce_corr_batch2 import req, BASE, WINNERS_PATH

PASSERS = [
    ("e7NpQkJz", "B4_9_2r9_w25", 1.87, 1.19, 0.0727, 7, "SECTOR", 8, "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.75 * group_rank(img_feat1_pca6_us_day1, sector)"),
    ("GrXaOO63", "B5_5_2r9_w30_sub", 1.76, 1.01, 0.1001, 8, "SUBINDUSTRY", 10, "0.30 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + 0.70 * group_rank(ts_zscore(img_feat1_pca6_us_day1, 252), subindustry)"),
    ("xAV6bbQl", "B5_7_N1L_w35_ind", 1.74, 1.19, 0.0808, 7, "INDUSTRY", 10, "0.35 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.65 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)"),
    ("wp3mbbz1", "B5_9_A1e_w25_ind", 1.87, 1.40, 0.1172, 8, "INDUSTRY", 8, "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.75 * group_rank(ts_rank(overall_sentiment_score, 126), industry)"),
    ("3q1bjJ6N", "B6_1_A1e_w15_ind", 2.02, 1.37, 0.1643, 8, "INDUSTRY", 8, "0.15 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.85 * group_rank(ts_rank(overall_sentiment_score, 126), industry)"),
    ("e7Np6EqJ", "B6_2_A1e_w10_ind", 2.08, 1.28, 0.2049, 8, "INDUSTRY", 8, "0.10 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.90 * group_rank(ts_rank(overall_sentiment_score, 126), industry)"),
    ("GrXag93o", "B6_3_A1e_w20_sub", 2.01, 1.46, 0.1183, 8, "SUBINDUSTRY", 10, "0.20 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + 0.80 * group_rank(ts_rank(overall_sentiment_score, 252), subindustry)"),
    ("vRZqOPJA", "B6_4_2r9_w20_sec", 1.77, 1.08, 0.0646, 7, "SECTOR", 10, "0.20 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.80 * group_rank(img_feat1_pca6_us_day1, sector)"),
    ("9q8vEkA2", "B6_5_2r9_w25_sec_d12", 1.85, 1.18, 0.0597, 7, "SECTOR", 12, "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.75 * group_rank(img_feat1_pca6_us_day1, sector)"),
    ("gJXAWLRJ", "B6_6_N1L_w30_ind", 1.66, 1.10, 0.0729, 7, "INDUSTRY", 10, "0.30 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.70 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)"),
    ("YP8rxY2w", "B6_7_N1L_w30_ind_d12", 1.64, 1.09, 0.0672, 7, "INDUSTRY", 12, "0.30 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.70 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)"),
]

existing = json.load(open(WINNERS_PATH)) if os.path.exists(WINNERS_PATH) else []
seen = {w["alpha_id"] for w in existing}

for aid, name, sh, fit, to, ops, neut, decay, expr in PASSERS:
    time.sleep(6)
    r = req("GET", f"{BASE}/alphas/{aid}/check")
    if r and r.status_code == 200 and r.text.strip():
        checks = r.json().get("is", {}).get("checks", [])
        pc = next((c for c in checks if c.get("name") == "PROD_CORRELATION"), {})
        sc = next((c for c in checks if c.get("name") == "SELF_CORRELATION"), {})
        pv, pr = pc.get("value"), pc.get("result")
        sv, sr = sc.get("value"), sc.get("result")
        print(f"{aid} ({name}): Sh={sh} Fit={fit} Ops={ops} PROD={pv} ({pr}) SELF={sv} ({sr})", flush=True)
        if pv is not None and pv < 0.70 and aid not in seen:
            existing.append({
                "alpha_id": aid, "name": name, "sharpe": sh, "fitness": fit, "turnover": to,
                "ops": ops, "neut": neut, "decay": decay, "expression": expr,
                "prod_corr": pv, "prod_result": pr,
                "self_corr": sv, "self_result": sr,
            })
            seen.add(aid)
    else:
        print(f"{aid} ({name}): status={r.status_code if r else None} len={len(r.text) if r else 0}", flush=True)

with open(WINNERS_PATH, "w") as f:
    json.dump(existing, f, indent=2)
print("Total winners:", len(existing), flush=True)
