from reduce_corr_batch3 import run_batch

if __name__ == "__main__":
    cands_b5 = [
        ("B5_1_2r9_w20_sub", "0.20 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + 0.80 * group_rank(ts_zscore(img_feat1_pca6_us_day1, 252), subindustry)", "SUBINDUSTRY", 10),
        ("B5_2_2r9_w15_sec", "0.15 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.85 * group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 8),
        ("B5_3_2r9_w25_sub", "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, subindustry) + 0.75 * group_rank(img_feat1_pca6_us_day1, subindustry)", "SUBINDUSTRY", 8),
        ("B5_4_2r9_w25_ind", "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, industry) + 0.75 * group_rank(ts_rank(img_feat1_pca6_us_day1, 126), industry)", "INDUSTRY", 10),
        ("B5_5_2r9_w30_sub", "0.30 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + 0.70 * group_rank(ts_zscore(img_feat1_pca6_us_day1, 252), subindustry)", "SUBINDUSTRY", 10),
        ("B5_6_3q1_w25_ind", "0.25 * group_rank(ts_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, 126), industry) + 0.75 * group_rank(img_feat1_pca6_us_day1, industry)", "INDUSTRY", 8),
        ("B5_7_N1L_w35_ind", "0.35 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.65 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
        ("B5_8_N1L_w30_sub", "0.30 * group_rank(ts_rank(atm_call_option_delta_value, 126), subindustry) + 0.70 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 252), subindustry)", "SUBINDUSTRY", 10),
        ("B5_9_A1e_w25_ind", "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.75 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 8),
        ("B5_10_rK9_w25_sub", "0.25 * group_rank(ts_rank(atm_call_option_delta_value, 63), subindustry) + 0.75 * group_rank(ts_backfill(vec_avg(beat_precision_rate), 60), subindustry)", "SUBINDUSTRY", 10),
    ]
    run_batch("Batch5", cands_b5)
