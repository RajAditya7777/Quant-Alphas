from reduce_corr_batch3 import run_batch

if __name__ == "__main__":
    cands_b4 = [
        ("B4_1_arh_img", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(img_feat1_pca6_us_day1, 63), industry)", "INDUSTRY", 10),
        ("B4_2_arh_img_ns", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(img_feat1_pca6_us_day1, 63), industry) - group_rank(ts_rank(average_negative_sentiment_score_1, 60), industry)", "INDUSTRY", 10),
        ("B4_3_arh_img_mdl", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(img_feat1_pca6_us_day1, 63), industry) + group_rank(ts_rank(mdl313_iai, 252), industry)", "INDUSTRY", 10),
        ("B4_4_arh_bpr", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), subindustry) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry)", "SUBINDUSTRY", 10),
        ("B4_5_img_bpr", "group_rank(ts_rank(img_feat1_pca6_us_day1, 63), subindustry) + group_rank(ts_rank(ts_backfill(vec_avg(beat_precision_rate), 60), 126), subindustry)", "SUBINDUSTRY", 10),
        ("B4_6_arh_sent", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
        ("B4_7_img_sent", "group_rank(ts_rank(img_feat1_pca6_us_day1, 63), industry) + group_rank(ts_rank(overall_sentiment_score, 126), industry)", "INDUSTRY", 10),
        ("B4_8_arh_img_pol", "group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry) + group_rank(ts_rank(img_feat1_pca6_us_day1, 63), industry) + group_rank(ts_rank(mean_polarity_assetutilization_summary, 252), industry)", "INDUSTRY", 10),
        ("B4_9_2r9_w25", "0.25 * group_rank(ts_delta(avg_first_biasfree_price_target_estimate, 63) / close, sector) + 0.75 * group_rank(img_feat1_pca6_us_day1, sector)", "SECTOR", 8),
        ("B4_10_N1L_w25", "0.25 * group_rank(ts_rank(atm_call_option_delta_value, 63), industry) + 0.75 * group_rank(ts_rank(actual_earnings_last_quarter_medium_term, 126), industry)", "INDUSTRY", 10),
    ]
    run_batch("Batch4", cands_b4)
