import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: filing_sentiment + trade_when
    ("trade_when(vec_avg(total_word_quantity_2) > 0, group_zscore(ts_zscore(vec_avg(aggregate_sentiment_score_2) / vec_avg(total_word_quantity_2), 504), sector), -1)", usa_settings("MARKET", 15)),
    # 1: filing_sentiment + finnews_nlp_scores
    ("group_rank(ts_rank(vec_avg(aggregate_sentiment_score_2), 60), sector) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector)", usa_settings("MARKET", 12)),
    # 2: finnews_nlp_scores + price_signal_dl
    ("-group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector) - group_rank(ts_rank(raw_trend_indicator_4, 60), sector)", usa_settings("MARKET", 10)),
    # 3: finnews_nlp_scores + equity_kpi_forecast
    ("group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), sector) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector)", usa_settings("INDUSTRY", 10)),
    # 4: finnews_nlp_scores + model313
    ("group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), sector) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector)", usa_settings("INDUSTRY", 10)),
    # 5: equity_kpi_forecast + model313
    ("group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) + group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry)", usa_settings("SECTOR", 10)),
    # 6: finnews_nlp_scores + dl_volume_pred
    ("group_rank(ts_rank(volume_ratio_prediction_from_news_image - volume_ratio_prediction_from_volume_image, 60), sector) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector)", usa_settings("MARKET", 10)),
    # 7: finnews_nlp_scores + analyst82
    ("group_rank(ts_rank(anl82_delta_ebtq_q1_predict, 60), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", usa_settings("MARKET", 10)),
    # 8: price_signal_dl + model313
    ("group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry) - group_rank(ts_rank(raw_trend_indicator_4, 60), industry)", usa_settings("MARKET", 10)),
    # 9: filing_sentiment + model313
    ("group_rank(ts_rank(vec_avg(aggregate_sentiment_score_2), 60), industry) + group_rank(ts_rank(ts_backfill(mdl313_iai, 60), 252), industry)", usa_settings("MARKET", 12)),
]

print("Submitting Batch 4 (10 expressions)...")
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
