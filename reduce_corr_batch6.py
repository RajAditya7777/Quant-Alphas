from reduce_corr_batch3 import run_batch

if __name__ == "__main__":
    cands_b6 = [
        ("B6_1_A1e_w15_ind", "0.15 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.85 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 8),
        ("B6_2_A1e_w10_ind", "0.10 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, industry) + 0.90 * group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 8),
        ("B6_3_A1e_w20_sub", "0.20 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 126) / close, subindustry) + 0.80 * group_rank(ts_rank(overall_sentiment_score, 252), subindustry)", "SUBINDUSTRY", 10),
        ("B6_4_2r9_w20_sec", "0.20 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.80 * group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 10),
        ("B6_5_2r9_w25_sec_d12", "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.75 * group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 12),
        ("B6_6_N1L_w30_ind", "0.30 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.70 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
        ("B6_7_N1L_w30_ind_d12", "0.30 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.70 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 12),
        ("B6_8_A1e_only_sent", "group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
        ("B6_9_2r9_only_img", "group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 10),
        ("B6_10_N1L_only_arh", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
    ]
    run_batch("Batch6", cands_b6)
