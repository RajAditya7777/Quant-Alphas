import sys, json, re, time
sys.path.insert(0, "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend")
import brain_lib as bl
BANK = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/aqp_bank_A.json"
_fcache = {}
OPS = {"group_rank","ts_rank","ts_zscore","ts_delta","ts_backfill","vec_avg","trade_when","rank","signed_power","group_neutralize","ts_decay_linear","ts_mean","zscore","winsorize","ts_av_diff","group_zscore","abs","log","sign","ts_std_dev","ts_sum","ts_corr","vec_sum","ts_scale","group_scale","ts_ir","ts_regression"}
GROUPS = {"industry","subindustry","sector","market"}
def field_dataset(s, name):
    if name in _fcache: return _fcache[name]
    r = bl._req(s, "GET", f"{bl.B}/data-fields/{name}", params={"instrumentType":"EQUITY","region":"USA","delay":1,"universe":"TOP3000"})
    ds = None
    if r.status_code == 200:
        ds = (r.json().get("dataset") or {}).get("id")
    _fcache[name] = ds
    return ds
def datasets_used(s, code):
    toks = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", code)) - OPS - GROUPS
    out = set()
    for t in toks:
        if t in ("close","adv20","volume","returns","open","high","low","vwap","cap"): out.add("pv1"); continue
        d = field_dataset(s, t)
        if d: out.add(d)
    return sorted(out)
def prod_endpoint(s, aid, max_wait=1200):
    t0=time.time()
    while time.time()-t0<max_wait:
        try:
            r=bl._req(s,"GET",f"{bl.B}/alphas/{aid}/correlations/prod")
        except SystemExit: raise
        except Exception as e:
            time.sleep(20); continue
        if r.status_code==200 and r.text.strip():
            return r.json().get("max")
        time.sleep(max(10,float(r.headers.get("Retry-After",3) or 3)))
    return None
def corr_retry(s, aid):
    c = bl.corr_check(s, aid)
    p = c.get("PROD_CORRELATION", (None,None)); sc = c.get("SELF_CORRELATION",(None,None))
    if sc[1] is None:
        time.sleep(120); c = bl.corr_check(s, aid); p = c.get("PROD_CORRELATION", (None,None))
    if p[1] is None:
        m = prod_endpoint(s, aid)
        if m is not None:
            c = dict(c); c["PROD_CORRELATION"] = ("ENDPOINT_MAX", m)
    return c
def bank(s, aid, c=None):
    sm = bl.alpha_summary(s, aid)
    if c is None: c = corr_retry(s, aid)
    p = c.get("PROD_CORRELATION",(None,None))[1]; sc = c.get("SELF_CORRELATION",(None,None))[1]
    q = bool(bl.is_pass(sm) and p is not None and sc is not None and p < 0.60 and sc < 0.70)
    rec = {"id": aid, "code": sm["code"], "neutralization": sm["settings"]["neutralization"], "decay": sm["settings"]["decay"],
           "sharpe": sm["sharpe"], "fitness": sm["fitness"], "turnover": sm["turnover"], "ops": sm["ops"],
           "datasets_used": datasets_used(s, sm["code"]), "prod_corr": p, "self_corr": sc, "qualifies": q,
           "checks_raw": {k: list(v) for k, v in c.items()}, "is_fails": sm["fails"]}
    bl.bank_append(BANK, rec)
    print(json.dumps({k: rec[k] for k in ("id","prod_corr","self_corr","qualifies","sharpe","fitness","neutralization","decay","datasets_used")}), flush=True)
    return rec
