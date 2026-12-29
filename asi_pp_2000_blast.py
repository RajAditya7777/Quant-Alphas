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
# Brand-new 2,000 Single-Dataset ASI PowerPool sims (<= 4 fields, <= 8 ops)
# Uses group_zscore + group_rank across adv20 thresholds & decay/neut combos
dl_flds = [
    "probability_label2_3quantile_5day_ohlcv",
    "probability_label2_3quantile_20day_ohlcv",
    "probability_label2_3quantile_60day_ohlcv",
    "quantile_label_3bucket_5day_ohlcv",
    "quantile_label_3bucket_60day_ohlcv",
]
for fld in dl_flds:
    for gop in ("group_rank", "group_zscore"):
        for op, ws in [("ts_delta", (4, 6, 8, 12, 16)), ("ts_zscore", (12, 18, 25, 45)), ("ts_rank", (25, 45, 75, 100))]:
            for w in ws:
                for grp in ("industry", "subindustry", "sector", "country"):
                    for neut in ("COUNTRY", "INDUSTRY", "SECTOR"):
                        for dec in (3, 5, 8):
                            for adv in ("0.35", "0.45", "0.55"):
                                expr = f"trade_when(rank(adv20) > {adv}, {gop}({op}({fld}, {w}), {grp}), -1)"
                                cands.append((f"ASI2K_{len(cands)}", expr, neut, dec))
                                if len(cands) >= 2000:
                                    break
                            if len(cands) >= 2000: break
                        if len(cands) >= 2000: break
                    if len(cands) >= 2000: break
                if len(cands) >= 2000: break
            if len(cands) >= 2000: break
        if len(cands) >= 2000: break
    if len(cands) >= 2000: break

cands = cands[:2000]
print(f"Prepared {len(cands)} fresh ASI PowerPool sims", flush=True)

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
            print(f"ASI2K Progress: {done_count}/{len(cands)} | Passes: {len(passing)}", flush=True)
            with open("asi_pp_2000_passing.json", "w") as f:
                json.dump(passing, f, indent=2)
        else:
            still.append((loc, batch))
    active = still

print(f"ASI2K FINISHED! Total simulated: {done_count} | Total passes: {len(passing)}", flush=True)
