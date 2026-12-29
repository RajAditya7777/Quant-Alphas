import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    # 0: filing_sentiment backfilled 252 + ts_zscore 504 + group_zscore sector
    ("group_zscore(ts_zscore(ts_backfill(vec_avg(aggregate_sentiment_score_2) / (vec_avg(total_word_quantity_2) + 1), 252), 504), sector)", usa_settings("MARKET", 21)),
    # 1: filing_sentiment ts_decay_linear 63 + group_zscore industry
    ("group_zscore(ts_zscore(ts_decay_linear(vec_avg(aggregate_sentiment_score_2) / (vec_avg(total_word_quantity_2) + 1), 63), 504), industry)", usa_settings("SECTOR", 15)),
    # 2: filing_sentiment positive - negative / total_word_quantity_2, backfilled (7 ops)
    ("group_zscore(ts_backfill((vec_avg(positive_sentiment_term_count_2) - vec_avg(negative_sentiment_term_count_2)) / vec_avg(total_word_quantity_2), 252), sector)", usa_settings("MARKET", 21)),
    # 3: filing_sentiment signed_power(group_rank(ts_decay_linear(...)))
    ("signed_power(group_rank(ts_decay_linear(vec_avg(aggregate_sentiment_score_2) / (vec_avg(total_word_quantity_2) + 1), 63), sector), 0.5)", usa_settings("MARKET", 15)),
    # 4: filing_sentiment ts_mean 63 + group_zscore subindustry
    ("group_zscore(ts_mean(vec_avg(aggregate_sentiment_score_2) / (vec_avg(total_word_quantity_2) + 1), 63), subindustry)", usa_settings("MARKET", 21)),
    # 5: filing_sentiment pos - neg raw ts_mean 63 (7 ops)
    ("group_zscore(ts_mean((vec_avg(positive_sentiment_term_count_2) - vec_avg(negative_sentiment_term_count_2)) / vec_avg(total_word_quantity_2), 63), sector)", usa_settings("SECTOR", 21)),
    # 6: forward_beta_risk: beta surprise probability
    ("group_zscore(ts_zscore(vec_avg(beta_risk_surprise_probability_2), 252), sector)", usa_settings("MARKET", 15)),
    # 7: forward_beta_risk: residual vol vs systematic risk
    ("group_zscore(ts_zscore(multifactor_residual_volatility_fast_d1, 252) - ts_zscore(systematic_risk_exposure_fast_d1, 252), sector)", usa_settings("MARKET", 15)),
    # 8: fundamental93 deferred tax expense
    ("group_zscore(ts_zscore(fnd93_deferred_tax_expense_11 - fnd93_deferred_tax_expense_31, 504), sector)", usa_settings("MARKET", 21)),
    # 9: event_relation strength * connection type
    ("group_zscore(ts_mean(vec_avg(relation_strength_score_general) * vec_avg(entity_connection_type_general), 20), sector)", usa_settings("MARKET", 15)),
]

print("Submitting Batch 3 (10 expressions)...")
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
