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

# Generate 100 Single-Dataset ASI PowerPool alphas (<= 4 fields, <= 8 ops)
cands = []
fields = [
    ("DL5_3q2", "probability_label2_3quantile_5day_ohlcv"),
    ("DL20_3q2", "probability_label2_3quantile_20day_ohlcv"),
    ("DL5_3q0", "probability_label0_3quantile_5day_ohlcv"),
    ("DL20_3q0", "probability_label0_3quantile_20day_ohlcv"),
    ("DL5_5q4", "probability_label4_5quantile_5day_ohlcv"),
]
for ftag, fld in fields:
    sign = "-" if "3q0" in ftag else ""
    for op in ("ts_delta", "ts_zscore"):
        windows = (2, 3, 5, 10, 20) if op == "ts_delta" else (10, 20, 40)
        for w in windows:
            for grp in ("industry", "subindustry", "sector"):
                if len(cands) >= 100:
                    break
                neut = "COUNTRY" if grp != "sector" else "INDUSTRY"
                dec = 4 if op == "ts_delta" else 6
                expr = f"trade_when(rank(adv20) > 0.40, {sign}group_rank({op}({fld}, {w}), {grp}), -1)"
                cands.append((f"S100_{ftag}_{op}_{w}_{grp[:3]}", expr, neut, dec))
            if len(cands) >= 100:
                break
        if len(cands) >= 100:
            break
    if len(cands) >= 100:
        break

cands = cands[:100]
print(f"Prepared {len(cands)} Single-Dataset ASI PowerPool sims", flush=True)

batches = [cands[i:i+10] for i in range(0, len(cands), 10)]
active = [] # (loc, batch)
b_idx = 0
completed_alphas = []

while b_idx < len(batches) or active:
    while b_idx < len(batches) and len(active) < 2:
        batch = batches[b_idx]
        payload = [mk_asi(e, n, d) for _, e, n, d in batch]
        r = req("POST", f"{BASE}/simulations", json=payload)
        if r and r.status_code in (200, 201):
            loc = r.headers.get("Location")
            active.append((loc, batch))
            print(f"Started batch {b_idx+1}/{len(batches)}: {loc.split('/')[-1]}", flush=True)
            b_idx += 1
        else:
            print(f"Retry batch {b_idx+1}: {r.status_code if r else None}", flush=True)
            time.sleep(10)
    time.sleep(8)
    still_active = []
    for loc, batch in active:
        d = req("GET", loc).json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "WARNING"):
            children = d.get("children", [])
            print(f"Finished {loc.split('/')[-1]} -> {st} ({len(children)} children)", flush=True)
            for idx, cid in enumerate(children):
                cr = req("GET", f"{BASE}/simulations/{cid}").json()
                aid = cr.get("alpha")
                if aid:
                    completed_alphas.append((batch[idx][0], aid))
        else:
            still_active.append((loc, batch))
    active = still_active

print(f"Total simulated: {len(completed_alphas)}. Filtering IS passes...", flush=True)
passing = []
for name, aid in completed_alphas:
    ar = req("GET", f"{BASE}/alphas/{aid}").json()
    isd = ar.get("is", {})
    fails = [c.get("name") for c in isd.get("checks", []) if c.get("result") == "FAIL"]
    sh, fit, ops = isd.get("sharpe"), isd.get("fitness"), isd.get("operatorCount")
    if not fails and sh and sh >= 1.58 and fit and fit >= 1.0 and (ops is None or ops <= 8):
        passing.append({"aid": aid, "name": name, "sh": sh, "fit": fit, "ops": ops})
        print(f"PASS {aid} ({name}): Sh={sh} Fit={fit} Ops={ops}", flush=True)

with open("asi_pp_scale_100_passing.json", "w") as f:
    json.dump(passing, f, indent=2)
print(f"Saved {len(passing)} passing alphas to asi_pp_scale_100_passing.json", flush=True)
