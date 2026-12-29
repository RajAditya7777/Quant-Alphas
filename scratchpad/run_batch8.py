import json
from brain_lib import session, usa_settings, multisim, alpha_summary, corr_check, bank_append

s = session()
OUT_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/usa_aqp_ultra_low_prod.json"

items = [
    ("group_rank(ts_zscore(accounts_receivable_total_6 / (accumulated_depreciation_2 + 1), 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(fnd93_deferred_tax_expense_11, 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(price_fluctuation_score, 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(price_movement_score, 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(ts_backfill(vec_avg(analyst_lix_score_qa), 120), 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(ts_backfill(vec_avg(anl83_aq_ifg_oec), 120), 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(ts_backfill(analyst_embedding_component_21, 120), 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(ts_backfill(vec_avg(asset_prediction_success_rate), 60), 252), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(surname_concentration_board, 504), industry)", usa_settings("INDUSTRY", 10)),
    ("group_rank(ts_zscore(ts_backfill(vec_avg(mdl68_1_score), 60), 252), industry)", usa_settings("INDUSTRY", 10)),
]

print("Submitting Batch 8 (10 single-dataset probes)...")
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
