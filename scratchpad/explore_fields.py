import json
from brain_lib import session, datafields

s = session()
ds_list = [
    "board_gov_stats", "board_network", "creator_signal_perf", "analyst_base_ref",
    "analyst_earnings_ibes", "earnings7", "finnews_nlp_scores", "equity_kpi_forecast",
    "earningscall_embed", "behavioral_signals", "dl_volume_pred", "analyst49",
    "analyst83", "fundamental23"
]
results = {}
for ds in ds_list:
    try:
        fs = datafields(s, ds, limit=50)
        good = [
            {
                "id": f["id"],
                "type": f.get("type"),
                "alphaCount": f.get("alphaCount"),
                "coverage": f.get("coverage"),
                "userCount": f.get("userCount"),
                "desc": (f.get("description") or "")[:90]
            }
            for f in fs
            if (f.get("alphaCount") or 9999) < 200 and (f.get("coverage") or 0) >= 0.35
        ]
        good.sort(key=lambda x: (x["alphaCount"] if x["alphaCount"] is not None else 9999, -(x["coverage"] or 0)))
        results[ds] = {"total": len(fs), "good_count": len(good), "top": good[:10]}
        print(f"{ds}: total={len(fs)}, good(<200, cov>=0.35)={len(good)}")
        for g in good[:6]:
            print(f"   {g['id']} ({g['type']}) ac={g['alphaCount']} cov={g['coverage']} uc={g['userCount']} | {g['desc']}")
    except Exception as e:
        print(f"{ds}: ERROR {e}")
json.dump(results, open("/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/scratchpad/explore_ds.json", "w"), indent=1)
