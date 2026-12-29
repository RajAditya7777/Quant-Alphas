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
    "Idea: Capture short-to-medium term shifts in deep learning return-quantile probabilities across liquid Asian equities while filtering illiquid micro-caps.\n"
    "Rationale for data used: dl_riskfree_returns quantile probability forecasts extract non-linear OHLCV dynamics, and adv20 filters out the bottom 40% least liquid stocks.\n"
    "Rationale for operators used: ts_delta or ts_zscore isolates fresh probability momentum rather than crowded static levels, group_rank removes industry/sector bias, and trade_when controls turnover."
)

cnn_desc = (
    "Idea: Capture medium-term cross-sectional continuation from deep learning chart pattern features across liquid Asian equities while filtering out illiquid micro-caps.\n"
    "Rationale for data used: chart_cnn_alpha extracts non-linear visual momentum and reversal structure from OHLCV charts, while adv20 ensures tradability above the 35th-40th liquidity percentile.\n"
    "Rationale for operators used: group_rank normalizes signals within peer groups to remove sector bias, and trade_when restricts turnover to liquid names."
)

# Load passing candidates from asi_pp_scale_100_passing.json and asi_pp_600_passing.json
dl_list = json.load(open("asi_pp_scale_100_passing.json"))
cnn_list = json.load(open("asi_pp_600_passing.json"))

# Prioritize diverse windows/datasets: DL first (up to 2-3 if PowerPoolCorr < 0.50), then CNN
cands = []
# Pick diverse DL windows: 20d zscore, 5d delta, 20d delta, 10d zscore, etc.
for x in sorted(dl_list, key=lambda k: -k["sh"]):
    cands.append((x["aid"], x["name"], x["sh"], dl_desc))
for x in sorted(cnn_list, key=lambda k: -k["sh"]):
    if x["aid"] != "XgNZo3nm":
        cands.append((x["aid"], x["name"], x["sh"], cnn_desc))

submitted = []
for aid, name, sh, desc in cands:
    if len(submitted) >= 3:
        break
    # Check if already OS
    ar = req("GET", f"{BASE}/alphas/{aid}").json()
    if ar.get("stage") == "OS":
        continue
    # Patch PowerPoolSelected + description
    pr = req("PATCH", f"{BASE}/alphas/{aid}", json={
        "name": f"ASI_PP_{name[:24]}",
        "category": "PRICE_MOMENTUM",
        "tags": ["PowerPoolSelected"],
        "regular": {"description": desc},
    })
    if not pr or pr.status_code != 200:
        continue
    # Submit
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
        cls = [c.get("id") for c in ar2.get("classifications", [])]
        print(f"  SUCCESS OS! {aid} | Sh={sh} | cls={cls}", flush=True)
        submitted.append(aid)
    else:
        fails = [(c.get("name"), c.get("value")) for c in ar2.get("is", {}).get("checks", []) if c.get("result") == "FAIL"]
        print(f"  REJECTED {aid}: fails={fails}", flush=True)

print(f"Done! Submitted {len(submitted)} new PowerPool alphas today: {submitted}", flush=True)
