import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: model68 DREAM score
    ("group_zscore(ts_zscore(vec_avg(mdl68_1_score), 252), sector)", usa_settings("MARKET", 15)),
    # 1: model68 DREAM risk-adjusted momentum
    ("signed_power(group_zscore(ts_zscore(vec_avg(mdl68_1_ram), 252), sector), 0.5)", usa_settings("MARKET", 15)),
    # 2: model68 US RAM + raw
    ("group_zscore(ts_zscore(vec_avg(mdl68_ream_us_ram) - vec_avg(mdl68_raw), 252), industry)", usa_settings("MARKET", 12)),
    # 3: price_signal_dl trend + volume
    ("signed_power(group_zscore(ts_zscore(raw_trend_indicator_4, 252), sector) - group_zscore(ts_zscore(normalized_volume_indicator_0, 252), sector), 0.5)", usa_settings("MARKET", 12)),
    # 4: price_signal_dl trend alone
    ("group_zscore(ts_zscore(raw_trend_indicator_4, 252), sector)", usa_settings("SECTOR", 15)),
    # 5: filing_sentiment normalized by word count
    ("group_zscore(ts_zscore(vec_avg(aggregate_sentiment_score_2) / (vec_avg(total_word_quantity_2) + 1), 504), sector)", usa_settings("MARKET", 21)),
    # 6: news_sentiment_dl smoothed 20d
    ("group_zscore(ts_mean(vec_avg(mean_positive_word_sentiment_inferess) - vec_avg(max_negative_word_sentiment_inferess), 20), sector)", usa_settings("MARKET", 15)),
    # 7: news_sentiment_nlp smoothed 20d
    ("group_zscore(ts_mean(vec_avg(headline_sentence_sentiment_minimum) - vec_avg(headline_sentiwordnet_negative_polarity), 20), sector)", usa_settings("MARKET", 15)),
    # 8: dl_volume_pred news vs ohlcv
    ("signed_power(group_zscore(ts_zscore(volume_ratio_prediction_from_news_image, 252), sector) - group_zscore(ts_zscore(volume_ratio_prediction_from_ohlcv_image, 252), sector), 0.5)", usa_settings("MARKET", 10)),
    # 9: behavioral_signals flipped + smoothed
    ("group_zscore(ts_zscore(vec_avg(extreme_daily_return_indicator) - vec_avg(visual_price_path_shape_score), 504), sector)", usa_settings("SECTOR", 15)),
]

print("Submitting Batch 2 (10 expressions)...")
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
