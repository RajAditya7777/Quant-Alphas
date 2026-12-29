import json
import time
import requests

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

def req(method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for _ in range(6):
        try:
            r = sess.request(method, url, **kwargs)
            if r.status_code == 429:
                time.sleep(float(r.headers.get("Retry-After", 4)) + 0.5)
                continue
            if r.status_code in (502, 503, 504):
                time.sleep(4)
                continue
            return r
        except Exception:
            time.sleep(2)
    return None

def mk_payload(formula, neut="COUNTRY", decay=4, nan_h="ON"):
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
            "nanHandling": nan_h,
            "language": "FASTEXPR",
            "visualization": False,
        },
        "regular": formula,
    }

dl_fields = [
    ("DL20_3q2", "probability_label2_3quantile_20day_ohlcv"),
    ("DL5d_3q2", "probability_label2_3quantile_5day_ohlcv"),
    ("DL20_1b", "quantile_label_1bucket_20day_ohlcv"),
    ("DL5d_1b", "quantile_label_1bucket_5day_ohlcv_2"),
]
partner_fields = [
    ("CNN1m4", "img_feat1_malta_star4_asi_d1"),
    ("CNN1l3", "imgfeat_asi_leapstar3f1d1"),
    ("CNN2s1b", "img_feat2_malta_star1b1_asi_d1"),
    ("CNN2s2", "img_feat2_malta_star2_asi_d1"),
    ("CNN2l3", "imgfeat_asi_leapstar3f2d1"),
]
groups = ["industry", "subindustry", "sector", "country"]
advs = [0.35, 0.39, 0.42, 0.45]
wins = [10, 30, 45, 120]
decays = [2, 4, 6, 8]

all_cands = []
for dn, df in dl_fields:
    for pn, pf in partner_fields:
        for g in groups:
            for adv in advs:
                for w in wins:
                    for dec in decays:
                        if len(all_cands) >= 1000:
                            break
                        expr = f"trade_when(rank(adv20) > {adv}, group_rank(ts_rank({df}, {w}), {g}) + group_rank({pf}, {g}), -1)"
                        all_cands.append((f"B1K_{dn}_{pn}_{g[:3]}_a{int(adv*100)}_w{w}_d{dec}", expr, "COUNTRY", dec, "ON"))

batches = [all_cands[i:i+10] for i in range(550, len(all_cands), 10)]
print(f"Prepared remaining {len(batches)*10} STRICT sims in {len(batches)} x 10-pack Multi-Sims.", flush=True)

try:
    strict_bank = json.load(open("asi_strict_bank.json"))
except Exception:
    strict_bank = []
existing_ids = {x.get("alpha_id") for x in strict_bank}

active_parents = []
active_children = {}
batch_cursor = 0
max_concurrent_parents = 3
total_done = 0
new_passes = 0
start = time.time()

while (batch_cursor < len(batches) or active_parents or active_children) and (time.time() - start < 14400):
    while batch_cursor < len(batches) and (len(active_parents) + (1 if active_children else 0)) < max_concurrent_parents:
        items = batches[batch_cursor]
        payloads = [mk_payload(f, n, d, nh) for _, f, n, d, nh in items]
        r = req("POST", "https://api.worldquantbrain.com/simulations", json=payloads)
        if r and r.status_code == 201:
            loc = r.headers.get("Location")
            msid = loc.split("/")[-1] if loc else r.json().get("id")
            active_parents.append((batch_cursor + 1, msid, items))
            print(f"Queued Batch {batch_cursor+1}/{len(batches)} (10 sims): {msid}", flush=True)
            batch_cursor += 1
        else:
            if r and r.status_code == 401:
                print("401 Token Expired! Stopping cleanly.", flush=True)
                batch_cursor = len(batches)
                break
            time.sleep(8)
            break
        time.sleep(1.2)

    for bnum, msid, items in list(active_parents):
        r = req("GET", f"https://api.worldquantbrain.com/simulations/{msid}")
        if not r or r.status_code != 200:
            continue
        d = r.json()
        children = d.get("children", [])
        if children:
            active_parents.remove((bnum, msid, items))
            for i, cid in enumerate(children):
                cname = items[i][0] if i < len(items) else f"B{bnum}_{i}"
                cformula = items[i][1] if i < len(items) else ""
                active_children[cid] = (cname, cformula)
        elif d.get("status") == "ERROR":
            active_parents.remove((bnum, msid, items))

    for cid in list(active_children.keys()):
        cname, cformula = active_children[cid]
        r = req("GET", f"https://api.worldquantbrain.com/simulations/{cid}")
        if not r or r.status_code != 200:
            continue
        d = r.json()
        st = d.get("status")
        aid = d.get("alpha")
        if st in ("COMPLETE", "WARNING") or aid:
            del active_children[cid]
            total_done += 1
            ar_r = req("GET", f"https://api.worldquantbrain.com/alphas/{aid}")
            if not ar_r or ar_r.status_code != 200:
                continue
            ar = ar_r.json()
            ism = ar.get("is", {})
            op_cnt = ar.get("regular", {}).get("operatorCount")
            sh, ft, tv = ism.get("sharpe"), ism.get("fitness"), ism.get("turnover")
            fails = [f"{c.get('name')}({c.get('value')})" for c in ism.get("checks", []) if c.get("result") == "FAIL"]
            if not fails and (op_cnt is None or op_cnt <= 8):
                if aid not in existing_ids:
                    strict_bank.append({"name": cname, "alpha_id": aid, "sharpe": sh, "fitness": ft, "turnover": tv, "operatorCount": op_cnt, "formula": cformula})
                    existing_ids.add(aid)
                    new_passes += 1
                    if new_passes % 10 == 0:
                        strict_bank.sort(key=lambda x: (x.get("sharpe") or 0), reverse=True)
                        with open("asi_strict_bank.json", "w") as f:
                            json.dump(strict_bank, f, indent=2)
        elif st == "ERROR":
            del active_children[cid]
            total_done += 1

    if total_done % 50 == 0 and total_done > 0:
        print(f"Progress: {total_done}/1000 done | New Strict Passes: {new_passes}", flush=True)

    if active_parents or active_children:
        time.sleep(5)

strict_bank.sort(key=lambda x: (x.get("sharpe") or 0), reverse=True)
with open("asi_strict_bank.json", "w") as f:
    json.dump(strict_bank, f, indent=2)
print(f"\n1000-SIM BLAST DONE! Completed={total_done} | New Strict Passes={new_passes} | Total Strict Bank={len(strict_bank)}")
