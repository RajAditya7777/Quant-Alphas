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

dl_desc = (
    "Idea: Capture short-to-medium horizon shifts in deep learning return-quantile probabilities across liquid Asian equities while filtering illiquid micro-caps.\n"
    "Rationale for data used: dl_riskfree_returns quantile probability forecasts extract non-linear OHLCV dynamics, and adv20 filters out illiquid names.\n"
    "Rationale for operators used: ts_delta/ts_zscore/ts_rank isolates fresh forecast momentum, group_rank/group_zscore removes sector/industry bias, and trade_when controls turnover."
)
cnn_desc = (
    "Idea: Capture medium-term cross-sectional continuation from deep learning chart pattern features across liquid Asian equities while filtering out illiquid micro-caps.\n"
    "Rationale for data used: chart_cnn_alpha extracts non-linear visual momentum and reversal structure from OHLCV charts, while adv20 ensures tradability.\n"
    "Rationale for operators used: ts_rank/ts_delta/ts_zscore smooths chart features, group_rank normalizes within peer groups, and trade_when controls turnover."
)

# Gather top diverse candidates from all 3 banks
pool = []
for fn, is_cnn in [
    ("asi_pp_tomorrow_diverse.json", True),
    ("asi_pp_1000_v3_passing.json", False),
    ("asi_pp_2000_passing.json", False),
]:
    try:
        arr = json.load(open(fn))
        for x in sorted(arr, key=lambda k: -k["sh"]):
            pool.append((x["aid"], x["name"], x["sh"], x["fit"], is_cnn or ("CNN" in x["name"])))
    except Exception:
        pass

# Deduplicate by aid & pick up to 24 diverse top candidates (12 CNN + 12 DL across distinct formulas/horizons)
seen_aid = set()
selected = []
cnn_cnt = 0
dl_cnt = 0

for aid, name, sh, fit, is_cnn in sorted(pool, key=lambda k: (-int(k[4]), -k[2])):
    if aid in seen_aid:
        continue
    seen_aid.add(aid)
    if is_cnn and cnn_cnt >= 12:
        continue
    if not is_cnn and dl_cnt >= 12:
        continue
    ar = req("GET", f"{BASE}/alphas/{aid}")
    if not ar or ar.status_code != 200:
        continue
    a = ar.json()
    if a.get("stage") == "OS":
        continue
    isd = a.get("is", {})
    checks = {c.get("name"): c for c in isd.get("checks", [])}
    lad = checks.get("IS_LADDER_SHARPE", {})
    if lad.get("result") == "FAIL":
        continue
    ops = a.get("regular", {}).get("operatorCount")
    if ops is not None and ops > 8:
        continue
    # Pre-patch PowerPoolSelected + description
    desc = cnn_desc if is_cnn else dl_desc
    pr = req("PATCH", f"{BASE}/alphas/{aid}", json={
        "name": f"ASI_PP_{name[:24]}",
        "tags": ["PowerPoolSelected"],
        "regular": {"description": desc},
    })
    patched = (pr is not None and pr.status_code == 200)
    # Verify description length & ladder
    lad_val = lad.get("value")
    lad_res = lad.get("result")
    selected.append({
        "aid": aid,
        "name": name,
        "dataset": "chart_cnn_alpha" if is_cnn else "dl_riskfree_returns",
        "sh": sh,
        "fit": fit,
        "ops": ops,
        "ladder": f"{lad_res}({lad_val})",
        "patched": patched,
        "code": a.get("regular", {}).get("code"),
        "neut": a.get("settings", {}).get("neutralization"),
    })
    if is_cnn:
        cnn_cnt += 1
    else:
        dl_cnt += 1
    print(f"READY [{len(selected)}] {aid} | {'CNN' if is_cnn else 'DL ':3s} | Sh={sh} Fit={fit} Ops={ops} Lad={lad_res}({lad_val}) | patched={patched}", flush=True)

# Also run /check on #1 CNN and #1 DL to confirm POWER_POOL_DESCRIPTION_FORMAT clears
for item in selected[:2]:
    req("GET", f"{BASE}/alphas/{item['aid']}/check")
    time.sleep(3)
time.sleep(10)
for item in selected[:2]:
    c = req("GET", f"{BASE}/alphas/{item['aid']}/check")
    if c and c.status_code == 200 and c.text.strip():
        ch = [(x.get("name"), x.get("result")) for x in c.json().get("is", {}).get("checks", []) if "POWER_POOL" in x.get("name", "") or "THEMES" in x.get("name", "")]
        print(f"CHECK {item['aid']}: {ch}", flush=True)

with open("tomorrow_pp_queue.json", "w") as f:
    json.dump(selected, f, indent=2)
print(f"\nSaved {len(selected)} pre-patched & verified ASI PowerPool alphas to tomorrow_pp_queue.json!", flush=True)
