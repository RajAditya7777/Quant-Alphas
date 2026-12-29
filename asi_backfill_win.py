import requests
import json
import time
import sys

token = open('brain_token.txt').read().strip()
sess = requests.Session()
sess.headers.update({
    'Authorization': f'Bearer {token}',
    'Cookie': f't={token}',
    'Content-Type': 'application/json',
    'Origin': 'https://platform.worldquantbrain.com',
    'Referer': 'https://platform.worldquantbrain.com/',
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
})

def req(method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for _ in range(5):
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

# Quick check on xAlPAA5w Ladder value
xr = req("GET", "https://api.worldquantbrain.com/alphas/xAlPAA5w").json()
print("xAlPAA5w Ladder:", [c for c in xr.get("is", {}).get("checks", []) if c.get("name") == "IS_LADDER_SHARPE"], flush=True)

def mk_bf(grp, bf=60):
    eps_bf = f"ts_backfill(anl4_afv4_eps_mean, {bf})"
    d = f"group_rank(ts_rank(ts_delta({eps_bf}, 60) / (close + 0.0001), 252), {grp})"
    e = f"group_rank(ts_rank({eps_bf} / (close + 0.0001), 252), {grp})"
    c = f"group_rank(ts_rank(img_feat1_malta_star4_asi_d1, 60), {grp})"
    return f"0.45 * {d} + 0.30 * {e} + 0.25 * {c}", f"0.40 * {d} + 0.35 * {e} + 0.25 * {c}"

f_c60, f_c60_35 = mk_bf("country", 60)
f_c120, _ = mk_bf("country", 120)
f_i60, _ = mk_bf("industry", 60)
f_s60, _ = mk_bf("subindustry", 60)

cands = [
    ("BF1_Ind_Cty60_D4", f_c60, "INDUSTRY", 4),
    ("BF2_Ind_Cty60_D2", f_c60, "INDUSTRY", 2),
    ("BF3_Ind_Cty60_D6", f_c60, "INDUSTRY", 6),
    ("BF4_Ind_Cty120_D4", f_c120, "INDUSTRY", 4),
    ("BF5_Ind_Cty60_35_D4", f_c60_35, "INDUSTRY", 4),
    ("BF6_Ind_Ind60_D4", f_i60, "INDUSTRY", 4),
    ("BF7_Sub_Sub60_D4", f_s60, "SUBINDUSTRY", 4),
    ("BF8_Cty_Cty60_D4", f_c60, "COUNTRY", 4),
]

dispatched = {}
for name, formula, neut, decay in cands:
    payload = {
        "type": "REGULAR",
        "settings": {
            "instrumentType": "EQUITY", "region": "ASI", "universe": "MINVOL1M",
            "delay": 1, "decay": decay, "neutralization": neut, "truncation": 0.08,
            "pasteurization": "ON", "unitHandling": "VERIFY", "nanHandling": "OFF",
            "language": "FASTEXPR", "visualization": False
        },
        "regular": formula
    }
    r = req("POST", "https://api.worldquantbrain.com/simulations", json=payload)
    if r and r.status_code == 201:
        loc = r.headers.get("Location")
        sid = loc.split("/")[-1] if loc else r.json().get("id")
        dispatched[name] = {"sim_id": sid, "formula": formula}
        print(f"✅ Queued {name}: {sid}", flush=True)
    time.sleep(0.7)

print(f"\nQueued {len(dispatched)}/{len(cands)}. Polling...", flush=True)
pending = dict(dispatched)
asi_bank = []
submitted_one = False
start = time.time()

while pending and (time.time() - start < 480):
    for name in list(pending.keys()):
        sid = pending[name]["sim_id"]
        r = req("GET", f"https://api.worldquantbrain.com/simulations/{sid}")
        if not r or r.status_code != 200:
            continue
        d = r.json()
        st = d.get("status")
        aid = d.get("alpha")
        if st in ("COMPLETE", "WARNING") or aid:
            del pending[name]
            ar_r = req("GET", f"https://api.worldquantbrain.com/alphas/{aid}")
            if not ar_r or ar_r.status_code != 200:
                continue
            ar = ar_r.json()
            ism = ar.get("is", {})
            sh, ft, tv = ism.get("sharpe"), ism.get("fitness"), ism.get("turnover")
            failed_checks = [c.get("name") for c in ism.get("checks", []) if c.get("result") == "FAIL"]
            ok = len(failed_checks) == 0
            print(f"{'🌟' if ok else '•'} {name:22s} ({aid}): Sh={sh} | Fit={ft} | Turn={tv} | Fails={failed_checks}", flush=True)
            if ok:
                asi_bank.append({"name": name, "alpha_id": aid, "sharpe": sh, "fitness": ft, "turnover": tv, "formula": dispatched[name]["formula"]})
                if not submitted_one:
                    print(f"  🚀 Submitting {aid}...", flush=True)
                    sr = req("POST", f"https://api.worldquantbrain.com/alphas/{aid}/submit")
                    if sr and sr.status_code in (200, 201):
                        for p in range(20):
                            time.sleep(5)
                            ar2_r = req("GET", f"https://api.worldquantbrain.com/alphas/{aid}")
                            if ar2_r and ar2_r.status_code == 200 and ar2_r.json().get("stage") == "OS":
                                ar2 = ar2_r.json()
                                print(f"\n🎉🎉🎉 ASI POWERPOOL SUCCESS! {aid} ({name}) IS STAGE OS! 🎉🎉🎉", flush=True)
                                submitted_one = True
                                with open("asi_first_submission.json", "w") as out:
                                    json.dump({"name": name, "alpha_id": aid, "stage": "OS", "status": ar2.get("status"), "dateSubmitted": ar2.get("dateSubmitted"), "is": ar2.get("is")}, out, indent=2)
                                break
                            gr = req("GET", f"https://api.worldquantbrain.com/alphas/{aid}/submit")
                            if gr and gr.status_code == 404:
                                print("  Dropped 404.", flush=True)
                                break
                            if gr and gr.status_code in (200, 403) and len(gr.text) > 10:
                                gd = gr.json()
                                cmap = {c.get('name'): f"{c.get('result')}({c.get('value')})" for c in gd.get('is', {}).get('checks', [])}
                                print(f"  Checks: PROD={cmap.get('PROD_CORRELATION')} | SELF={cmap.get('SELF_CORRELATION')}", flush=True)
                                break
        elif st == "ERROR":
            del pending[name]
            print(f"❌ {name}: {d.get('message')}", flush=True)
    if pending:
        time.sleep(5)

asi_bank.sort(key=lambda x: (x.get("sharpe") or 0), reverse=True)
with open("asi_powerpool_bank.json", "w") as f:
    json.dump(asi_bank, f, indent=2)
print(f"\n=== ASI BACKFILL WIN DONE! Submitted: {submitted_one} | Saved ASI passing: {len(asi_bank)} ===")
