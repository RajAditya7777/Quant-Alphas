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

desc = (
    "Idea: Capture medium-horizon shifts in deep learning return-quantile probabilities across liquid Asian equities while filtering illiquid micro-caps.\n"
    "Rationale for data used: dl_riskfree_returns quantile probability forecasts extract non-linear OHLCV dynamics, and adv20 filters out illiquid names.\n"
    "Rationale for operators used: ts_delta/ts_zscore/ts_rank isolates fresh forecast momentum, group_rank/group_zscore removes sector/industry bias, and trade_when controls turnover."
)

# Try top diverse candidates from asi_pp_1000_v3_passing.json (which has 60d/20d/CNN) and asi_pp_2000_passing.json
cands = []
for fn in ("asi_pp_1000_v3_passing.json", "asi_pp_2000_passing.json"):
    try:
        arr = json.load(open(fn))
        for x in sorted(arr, key=lambda k: -k["sh"])[:25]:
            cands.append((x["aid"], x["name"], x["sh"]))
    except Exception:
        pass

for aid, name, sh in cands:
    ar = req("GET", f"{BASE}/alphas/{aid}").json()
    if ar.get("stage") == "OS":
        continue
    pr = req("PATCH", f"{BASE}/alphas/{aid}", json={
        "name": f"ASI_PP_{name[:24]}",
        "tags": ["PowerPoolSelected"],
        "regular": {"description": desc},
    })
    if not pr or pr.status_code != 200:
        continue
    sr = req("POST", f"{BASE}/alphas/{aid}/submit")
    print(f"Try {aid} ({name}, Sh={sh}) -> POST {sr.status_code if sr else None}", flush=True)
    if not sr or sr.status_code not in (200, 201):
        continue
    for _ in range(45):
        time.sleep(4)
        g = req("GET", f"{BASE}/alphas/{aid}/submit")
        if g.status_code != 200 or g.text.strip():
            break
    ar2 = req("GET", f"{BASE}/alphas/{aid}").json()
    if ar2.get("stage") == "OS":
        print(f"SUCCESS OS! {aid} | Sh={sh} | cls={[c.get('id') for c in ar2.get('classifications', [])]}", flush=True)
        break
    else:
        print(f"  REJECTED {aid}", flush=True)
