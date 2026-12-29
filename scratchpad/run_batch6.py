import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: analyst_revision_horizons + earnings_chart_dl (5 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) - group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 1: analyst_revision_horizons + earnings_chart_dl signed_power sector (6 ops)
    ("signed_power(group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), sector) - group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), sector), 0.5)", usa_settings("SECTOR", 10)),
    # 2: analyst_revision_horizons + equity_kpi_forecast (7 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry)", usa_settings("INDUSTRY", 10)),
    # 3: analyst_revision_horizons + analyst82 (5 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(anl82_delta_ebtq_q1_predict, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 4: analyst_revision_horizons + finnews_nlp_scores + earnings_chart_dl (8 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), sector) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), sector) - group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), sector)", usa_settings("SECTOR", 10)),
    # 5: analyst_revision_horizons + finnews_nlp_scores + analyst82 (8 ops)
    ("group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry) + group_rank(ts_rank(anl82_delta_ebtq_q1_predict, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 6: analyst_count_decreasing_annual_ebitda_7d_long + finnews_nlp_scores (6 ops)
    ("-group_rank(ts_rank(analyst_count_decreasing_annual_ebitda_7d_long, 60), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 7: actual_revenue_last_quarter_medium + equity_kpi_forecast (7 ops)
    ("group_rank(ts_rank(actual_revenue_last_quarter_medium, 126), sector) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), sector)", usa_settings("SECTOR", 10)),
    # 8: equity_kpi_forecast + earnings_chart_dl (7 ops)
    ("group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), industry) - group_rank(ts_rank(likelihood_quantile_5_group_2_50day_return, 60), industry)", usa_settings("INDUSTRY", 10)),
    # 9: analyst_revision_horizons + earnings_chart_dl (ts_zscore + group_zscore + signed_power, MARKET neut) (6 ops)
    ("signed_power(group_zscore(ts_zscore(actual_earnings_last_quarter_medium_term, 252), sector) - group_zscore(ts_zscore(likelihood_quantile_5_group_2_50day_return, 252), sector), 0.5)", usa_settings("MARKET", 12)),
]

print("Submitting Batch 6 (10 expressions)...")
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
