import requests, time, json

token = open("brain_token.txt").read().strip()
sess = requests.Session()
sess.headers.update({
    "Authorization": f"Bearer {token}",
    "Cookie": f"t={token}",
    "Content-Type": "application/json",
    "Origin": "https://platform.worldquantbrain.com",
    "Referer": "https://platform.worldquantbrain.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
})
BASE = "https://api.worldquantbrain.com"

def req(method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for _ in range(6):
        try:
            r = sess.request(method, url, **kwargs)
            if r.status_code == 429:
                time.sleep(float(r.headers.get("Retry-After", 4)) + 0.5)
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3)
                continue
            return r
        except Exception:
            time.sleep(2)
    return None

def mk_asi(regular, neut="COUNTRY", decay=4):
    return {
        "type": "REGULAR",
        "settings": {
            "instrumentType": "EQUITY",
            "region": "ASI",
            "universe": "MINVOL1M",
            "delay": 1,
            "decay": decay,
            "neutralization": neut,
            "truncation": 0.08,
            "pasteurization": "ON",
            "unitHandling": "VERIFY",
            "nanHandling": "ON",
            "language": "FASTEXPR",
            "visualization": False,
        },
        "regular": regular,
    }

cands = []
# 1. Diverse dl_riskfree_returns Single-Dataset (<= 4 fields, <= 8 ops) - long/short windows & sector/country/subindustry
dl_flds = [
    "probability_label2_3quantile_60day_ohlcv",
    "quantile_label_3bucket_5day_ohlcv",
    "quantile_label_3bucket_60day_ohlcv",
    "quantile_label_4bucket_5day_ohlcv",
    "quantile_label_4bucket_60day_ohlcv",
]
for fld in dl_flds:
    for op, ws in [("ts_delta", (3, 7, 14, 21, 30)), ("ts_zscore", (15, 25, 40, 60)), ("ts_rank", (30, 60, 90, 126))]:
        for w in ws:
            for grp in ("sector", "industry", "subindustry"):
                for neut in ("SECTOR", "INDUSTRY", "COUNTRY"):
                    for dec in (4, 6):
                        for adv in ("0.40", "0.50"):
                            expr = f"trade_when(rank(adv20) > {adv}, group_rank({op}({fld}, {w}), {grp}), -1)"
                            cands.append((f"DLV3_{len(cands)}", expr, neut, dec))

# 2. Diverse chart_cnn_alpha Single-Dataset pairs with ts_rank / ts_delta / ts_zscore
cnn_f1 = ["imgfeat_asi_eqstar6f3d1", "imgfeat_asi_eqstar5f2d1", "imgfeat_asi_eqstar4f2d1", "imgfeat_asi_leapstar6f2d1"]
cnn_f2 = ["imgfeat_asi_leapstar3f3d1", "imgfeat_asi_eqstar4f3d1", "cnn_confidence_score0_q2_50d_equity2b2"]
for f1 in cnn_f1:
    for f2 in cnn_f2:
        if f1 == f2: continue
        for op, w in [("ts_rank", 40), ("ts_rank", 90), ("ts_delta", 15), ("ts_zscore", 30)]:
            for grp in ("industry", "subindustry", "sector"):
                for neut in ("COUNTRY", "INDUSTRY"):
                    for dec in (4, 6):
                        expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f1}, {w}), {grp}) + group_rank({f2}, {grp}), -1)"
                        cands.append((f"CNNV3_{len(cands)}", expr, neut, dec))

cands = cands[:1000]
print(f"Prepared {len(cands)} fresh Single-Dataset ASI PowerPool sims", flush=True)

batches = [cands[i:i+10] for i in range(0, len(cands), 10)]
active = []
b_idx = 0
passing = []
done_count = 0

while b_idx < len(batches) or active:
    while b_idx < len(batches) and len(active) < 2:
        batch = batches[b_idx]
        r = req("POST", f"{BASE}/simulations", json=[mk_asi(e, n, d) for _, e, n, d in batch])
        if r and r.status_code in (200, 201):
            loc = r.headers.get("Location")
            active.append((loc, batch))
            b_idx += 1
        else:
            time.sleep(10)
    time.sleep(10)
    still = []
    for loc, batch in active:
        d = req("GET", loc).json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "WARNING"):
            children = d.get("children", [])
            done_count += len(children)
            for idx, cid in enumerate(children):
                cr = req("GET", f"{BASE}/simulations/{cid}").json()
                aid = cr.get("alpha")
                if not aid: continue
                ar = req("GET", f"{BASE}/alphas/{aid}").json()
                isd = ar.get("is", {})
                fails = [c.get("name") for c in isd.get("checks", []) if c.get("result") == "FAIL"]
                sh, fit, ops = isd.get("sharpe"), isd.get("fitness"), isd.get("operatorCount")
                if not fails and sh and sh >= 1.58 and fit and fit >= 1.0 and (ops is None or ops <= 8):
                    passing.append({"aid": aid, "name": batch[idx][0], "sh": sh, "fit": fit, "ops": ops})
            print(f"Progress: {done_count}/{len(cands)} | Passes: {len(passing)}", flush=True)
            with open("asi_pp_1000_v3_passing.json", "w") as f:
                json.dump(passing, f, indent=2)
        else:
            still.append((loc, batch))
    active = still

print(f"FINISHED! Total simulated: {done_count} | Total passes: {len(passing)}", flush=True)
