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
# 1. Diverse chart_cnn_alpha Single-Dataset pairs (<= 4 fields, <= 8 ops)
cnn_f1 = ["imgfeat_asi_eqstar6f3d1", "imgfeat_asi_eqstar5f2d1", "imgfeat_asi_eqstar4f2d1", "imgfeat_asi_leapstar6f2d1", "asi_feature2_leapstar4b1d1_img"]
cnn_f2 = ["imgfeat_asi_leapstar3f3d1", "imgfeat_asi_eqstar4f3d1", "cnn_confidence_score0_q2_50d_equity2b2", "cnn_confidence_score0_q2_60d_equity2b2"]
for f1 in cnn_f1:
    for f2 in cnn_f2:
        if f1 == f2: continue
        for op, w in [("ts_rank", 60), ("ts_delta", 10), ("ts_zscore", 20)]:
            for grp in ("industry", "subindustry", "sector"):
                for neut in ("COUNTRY", "INDUSTRY", "SECTOR"):
                    for dec in (4, 6):
                        expr = f"trade_when(rank(adv20) > 0.40, group_rank({op}({f1}, {w}), {grp}) + group_rank({f2}, {grp}), -1)"
                        cands.append((f"TMW_CNN_{len(cands)}", expr, neut, dec))
                        if len(cands) >= 200: break
                    if len(cands) >= 200: break
                if len(cands) >= 200: break
            if len(cands) >= 200: break
        if len(cands) >= 200: break
    if len(cands) >= 200: break

# 2. intraday_pv_feats high-liquidity (adv20 > 0.70/0.75) + SECTOR/INDUSTRY neut
for fld in ["ask_price_30m_pre_close_2", "ask_price_60m_pre_close_2", "ask_price_30m_post_open"]:
    for adv in ("0.70", "0.75"):
        for w in (20, 60):
            for grp in ("sector", "industry"):
                for neut in ("SECTOR", "INDUSTRY"):
                    for dec in (6, 8):
                        expr = f"trade_when(rank(adv20) > {adv}, -group_rank(ts_zscore((close - {fld}) / (close + 0.0001), {w}), {grp}), -1)"
                        cands.append((f"TMW_IPV_{len(cands)}", expr, neut, dec))

cands = cands[:300]
print(f"Prepared {len(cands)} diverse ASI PowerPool sims for tomorrow", flush=True)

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
            print(f"TMW Progress: {done_count}/{len(cands)} | Passes: {len(passing)}", flush=True)
            with open("asi_pp_tomorrow_diverse.json", "w") as f:
                json.dump(passing, f, indent=2)
            break

print(f"TMW DONE! Total simulated: {done_count} | Passes: {len(passing)}", flush=True)
