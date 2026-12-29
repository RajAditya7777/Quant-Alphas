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

def mk_asi(regular, neut="COUNTRY", decay=6):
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
cnn_f1 = ["imgfeat_asi_eqstar6f3d1", "imgfeat_asi_eqstar5f2d1", "imgfeat_asi_eqstar4f2d1", "imgfeat_asi_leapstar6f2d1"]
cnn_f2 = ["imgfeat_asi_leapstar3f3d1", "imgfeat_asi_eqstar4f3d1"]
for f1 in cnn_f1:
    for f2 in cnn_f2:
        for op, w in [("ts_rank", 45), ("ts_rank", 90), ("ts_delta", 15)]:
            for grp in ("industry", "subindustry", "sector"):
                for neut in ("COUNTRY", "INDUSTRY", "SECTOR"):
                    for dec in (4, 6):
                        expr = f"trade_when(rank(adv20) > 0.45, group_zscore({op}({f1}, {w}), {grp}) + group_zscore({f2}, {grp}), -1)"
                        cands.append((f"CNNGZ_{len(cands)}", expr, neut, dec))
                        if len(cands) >= 150: break
                    if len(cands) >= 150: break
                if len(cands) >= 150: break
            if len(cands) >= 150: break
        if len(cands) >= 150: break
    if len(cands) >= 150: break

cands = cands[:150]
print(f"Prepared {len(cands)} CNN group_zscore ASI PowerPool sims", flush=True)

batches = [cands[i:i+10] for i in range(0, len(cands), 10)]
passing = []
done_count = 0

for batch in batches:
    while True:
        r = req("POST", f"{BASE}/simulations", json=[mk_asi(e, n, d) for _, e, n, d in batch])
        if r and r.status_code in (200, 201):
            loc = r.headers.get("Location")
            break
        time.sleep(10)
    while True:
        time.sleep(8)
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
            print(f"CNNGZ Progress: {done_count}/{len(cands)} | Passes: {len(passing)}", flush=True)
            with open("asi_pp_cnngz_passing.json", "w") as f:
                json.dump(passing, f, indent=2)
            break

print(f"CNNGZ DONE! Total simulated: {done_count} | Passes: {len(passing)}", flush=True)
