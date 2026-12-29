import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: filing_sentiment ts_decay_linear AFTER ts_zscore (6 ops)
    ("ts_decay_linear(group_zscore(ts_zscore(vec_avg(aggregate_sentiment_score_2) / vec_avg(total_word_quantity_2), 504), sector), 15)", usa_settings("MARKET", 10)),
    # 1: filing_sentiment ts_backfill 20 AFTER ts_zscore (6 ops)
    ("ts_backfill(group_zscore(ts_zscore(vec_avg(aggregate_sentiment_score_2) / vec_avg(total_word_quantity_2), 504), sector), 20)", usa_settings("SECTOR", 10)),
    # 2: finnews + equity_kpi_forecast (subindustry, SUBINDUSTRY neut) (7 ops)
    ("group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), subindustry)", usa_settings("SUBINDUSTRY", 10)),
    # 3: finnews + equity_kpi_forecast (signed_power 0.5, INDUSTRY neut) (8 ops)
    ("signed_power(group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry), 0.5)", usa_settings("INDUSTRY", 10)),
    # 4: finnews + atm_call_option_delta_value (5 ops)
    ("group_rank(ts_rank(atm_call_option_delta_value, 60), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 5: equity_kpi_forecast + atm_call_option_delta_value (7 ops)
    ("group_rank(ts_rank(atm_call_option_delta_value, 60), subindustry) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry)", usa_settings("SUBINDUSTRY", 10)),
    # 6: finnews + actual_earnings_last_quarter_medium_term (5 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 7: finnews + likelihood_quantile_5_group_2_50day_return (5 ops)
    ("group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 8: actual_earnings_last_quarter_medium_term + atm_call_option_delta_value (5 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), subindustry) + group_rank(ts_rank(atm_call_option_delta_value, 60), subindustry)", usa_settings("SUBINDUSTRY", 10)),
    # 9: equity_kpi_forecast + likelihood_quantile_5_group_2_50day_return (7 ops)
    ("group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), subindustry) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry)", usa_settings("SUBINDUSTRY", 10)),
]

print("Submitting Batch 5 (10 expressions)...")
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
