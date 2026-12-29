import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    ("signed_power(group_zscore(ts_zscore(lower_confidence_positive_sentiment_3 - average_negative_sentiment_score_5, 252), sector), 0.5)", usa_settings("SECTOR", 15)),
    ("group_zscore(ts_zscore(volume_ratio_prediction_from_news_image - volume_ratio_prediction_from_volume_image, 252), industry)", usa_settings("MARKET", 8)),
    ("signed_power(group_zscore(ts_zscore(volume_ratio_prediction_from_news_image, 252), sector) + group_zscore(ts_zscore(lower_confidence_positive_sentiment_3, 252), sector), 0.5)", usa_settings("MARKET", 12)),
    ("group_zscore(ts_zscore(vec_avg(price_path_curvature_measure) - vec_avg(salience_weighted_return_score), 252), sector)", usa_settings("MARKET", 15)),
    ("signed_power(ts_zscore(vec_avg(visual_price_path_shape_score), 504) - ts_zscore(vec_avg(extreme_daily_return_indicator), 504), 0.5)", usa_settings("SECTOR", 15)),
    ("group_zscore(ts_zscore(vec_avg(asset_prediction_success_rate) * vec_avg(asset_prediction_confidence_ratio_2), 252), sector)", usa_settings("MARKET", 15)),
    ("ts_zscore(vec_avg(asset_large_target_long_horizon_return) - vec_avg(asset_small_target_quick_horizon_return_2), 252)", usa_settings("SECTOR", 21)),
    ("group_zscore(ts_zscore(vec_avg(analyst_lix_score_qa) - vec_avg(anl83_aq_ifg_oec), 504), sector)", usa_settings("MARKET", 21)),
    ("group_zscore(ts_zscore(network_authority_centrality_metric - network_hub_centrality_metric, 504), sector)", usa_settings("MARKET", 21)),
    ("group_zscore(ts_zscore(personnel_join_rate_6m_total, 504), sector) - group_zscore(ts_zscore(network_eigenvector_centrality_metric, 504), sector)", usa_settings("MARKET", 21)),
]

print("Submitting Batch 1 (10 expressions)...")
res = multisim(s, items)
for idx, r in enumerate(res):
    if r["error"]:
        print(f"[{idx}] ERROR: {r['error']}")
        continue
    aid = r["alpha_id"]
    sm = alpha_summary(s, aid)
    print(f"[{idx}] {aid} | Sh={sm['sharpe']} Fit={sm['fitness']} TO={sm['turnover']} Ops={sm['ops']} Fails={sm['fails']}")
    if not sm["fails"] and (sm["ops"] or 99) <= 8 and (sm["sharpe"] or 0) >= 1.58 and (sm["fitness"] or 0) >= 1.0:
        cc = corr_check(s, aid)
        print(f"    -> STRICT PASS! Corr: {cc}")
        prod = cc.get("PROD_CORRELATION", (None, None))[1]
        selfc = cc.get("SELF_CORRELATION", (None, None))[1]
        if prod is not None and prod < 0.60:
            rec = {**sm, "prod_corr": prod, "self_corr": selfc, "checks": cc}
            bank_append(OUT_FILE, rec)
            print(f"    -> SAVED WINNER {aid} (prod={prod}, self={selfc})")
