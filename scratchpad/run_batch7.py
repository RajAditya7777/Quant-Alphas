import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: forum_sentiment + social_sent_score, signed_power, MARKET neut (8 ops)
    ("signed_power(ts_zscore(ts_backfill(vec_avg(common_word_frequency_count), 120), 252) - ts_zscore(ts_backfill(vec_avg(standardized_opinion_score), 120), 252), 0.5)", usa_settings("MARKET", 10)),
    # 1: same with NONE neut (8 ops)
    ("signed_power(ts_zscore(ts_backfill(vec_avg(common_word_frequency_count), 120), 252) - ts_zscore(ts_backfill(vec_avg(standardized_opinion_score), 120), 252), 0.5)", usa_settings("NONE", 15)),
    # 2: filtered_word_total_count + opinion_score_numeric, MARKET neut (8 ops)
    ("signed_power(ts_zscore(ts_backfill(vec_avg(filtered_word_total_count), 120), 252) - ts_zscore(ts_backfill(vec_avg(opinion_score_numeric), 120), 252), 0.5)", usa_settings("MARKET", 10)),
    # 3: ts_regression residual + zscore + signed_power, MARKET neut (7 ops)
    ("signed_power(zscore(ts_regression(ts_backfill(vec_avg(common_word_frequency_count), 120), ts_backfill(vec_avg(standardized_opinion_score), 120), 252, rettype=0)), 0.5)", usa_settings("MARKET", 10)),
    # 4: loughran_mcdonald + standardized_opinion_score ts_regression, MARKET neut (7 ops)
    ("signed_power(zscore(ts_regression(ts_backfill(vec_avg(loughran_mcdonald_sentiment_score), 120), ts_backfill(vec_avg(standardized_opinion_score), 120), 252, rettype=0)), 0.5)", usa_settings("MARKET", 10)),
    # 5: text_classification_f_score + standardized_opinion_score ts_regression, SECTOR neut (7 ops)
    ("signed_power(zscore(ts_regression(ts_backfill(vec_avg(text_classification_f_score), 120), ts_backfill(vec_avg(standardized_opinion_score), 120), 252, rettype=0)), 0.5)", usa_settings("SECTOR", 10)),
    # 6: afinn + opinion_score_numeric ts_regression, MARKET neut (7 ops)
    ("signed_power(zscore(ts_regression(ts_backfill(vec_avg(afinn_lexicon_sentiment_score), 120), ts_backfill(vec_avg(opinion_score_numeric), 120), 252, rettype=0)), 0.5)", usa_settings("MARKET", 10)),
    # 7: trade_when(volume > adv20, ts_regression(...), -1), MARKET neut (7 ops)
    ("trade_when(volume > adv20, ts_regression(ts_backfill(vec_avg(common_word_frequency_count), 120), ts_backfill(vec_avg(standardized_opinion_score), 120), 252, rettype=0), -1)", usa_settings("MARKET", 10)),
    # 8: analyst_revision_horizons + finnews_nlp_scores, signed_power(group_zscore), MARKET neut (6 ops)
    ("signed_power(group_zscore(ts_zscore(actual_earnings_last_quarter_medium_term, 252), sector) - group_zscore(ts_zscore(average_negative_sentiment_score_1, 60), sector), 0.5)", usa_settings("MARKET", 10)),
    # 9: analyst_revision_horizons + finnews_nlp_scores, ts_regression, MARKET neut (3 ops)
    ("signed_power(zscore(ts_regression(actual_earnings_last_quarter_medium_term, average_negative_sentiment_score_1, 252, rettype=0)), 0.5)", usa_settings("MARKET", 10)),
]

print("Submitting Batch 7 (10 expressions)...")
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
