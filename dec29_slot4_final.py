import requests, time, threading

token = open("brain_token.txt").read().strip()
BASE = "https://api.worldquantbrain.com"
TODAY = "2026-12-29"

def make_sess():
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {token}",
        "Cookie": f"t={token}",
        "Content-Type": "application/json",
        "Origin": "https://platform.worldquantbrain.com",
        "Referer": "https://platform.worldquantbrain.com/",
        "User-Agent": "Mozilla/5.0",
    })
    return s

def req(sess, method, url, **kwargs):
    kwargs.setdefault("timeout", 25)
    for _ in range(10):
        try:
            r = sess.request(method, url, **kwargs)
            if r.status_code == 429:
                time.sleep(min(25, float(r.headers.get("Retry-After", 3)) + 0.5))
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3)
                continue
            return r
        except Exception:
            time.sleep(2)
    return None

submit_lock = threading.Lock()
checked_ids = set()
submitted = []
done_flag = threading.Event()

def count_today(sess):
    r = req(sess, "GET", f"{BASE}/users/self/alphas?stage=OS&limit=10&order=-dateSubmitted")
    if not r or not r.ok:
        return 0
    return sum(1 for a in r.json().get("results", []) if str(a.get("dateSubmitted", "")).startswith(TODAY))

def try_submit(sess, aid, lbl):
    with submit_lock:
        if done_flag.is_set() or aid in checked_ids:
            return
        checked_ids.add(aid)
        if count_today(sess) >= 4:
            done_flag.set()
            return
    ar = req(sess, "GET", f"{BASE}/alphas/{aid}")
    if not ar or not ar.ok:
        return
    a = ar.json()
    if a.get("stage") == "OS":
        return
    is_ = a.get("is", {})
    reg = a.get("regular", {})
    s = a.get("settings", {})
    ops = reg.get("operatorCount") or 99
    if ops > 8 or (is_.get("sharpe") or 0) < 1.58 or (is_.get("fitness") or 0) < 1.0:
        return
    checks = {c["name"]: c for c in is_.get("checks", []) if "name" in c}
    if any(v.get("result") == "FAIL" for v in checks.values()):
        return

    for _ in range(18):
        if done_flag.is_set():
            return
        cr = req(sess, "GET", f"{BASE}/alphas/{aid}/check")
        if cr and cr.status_code == 200 and cr.text.strip():
            cl = cr.json().get("is", {}).get("checks", []) or cr.json().get("checks", [])
            bn = {c["name"]: c for c in cl if "name" in c}
            rs = bn.get("REGULAR_SUBMISSION", {})
            sc = bn.get("SELF_CORRELATION", {})
            pc = bn.get("PROD_CORRELATION", {})
            pp = bn.get("POWER_POOL_CORRELATION", {})
            y2 = bn.get("LOW_2Y_SHARPE", {})
            if rs.get("result") == "FAIL":
                print(f"[STOP] {aid} REGULAR_SUBMISSION FAIL", flush=True)
                done_flag.set()
                return
            if sc.get("result") not in (None, "PENDING") and (sc.get("result") == "FAIL" or pc.get("result") not in (None, "PENDING")):
                print(f"[CHK] {lbl} {aid} ({s.get('region')}) Sh={is_.get('sharpe')} Fit={is_.get('fitness')} TO={is_.get('turnover')} Ops={ops} | SELF={sc.get('result')}({sc.get('value')}) PROD={pc.get('result')}({pc.get('value')}) PP={pp.get('result')}({pp.get('value')}) 2Y={y2.get('result')}({y2.get('value')})", flush=True)
                if sc.get("result") == "PASS" and pc.get("result") == "PASS" and y2.get("result") != "FAIL":
                    with submit_lock:
                        if done_flag.is_set() or count_today(sess) >= 4:
                            done_flag.set()
                            return
                        region, univ = s.get("region", "ASI"), s.get("universe", "MINVOL1M")
                        desc = (
                            f"Idea: Capture cross-sectional equity alpha in {region} {univ} using orthogonal {lbl} signals.\n"
                            f"Rationale for data used: High-coverage {region} {univ} factors selected for low production and self correlation (< 0.70).\n"
                            f"Rationale for operators used: Applies compact cross-sectional ranking/z-scoring (<= 8 operators, <= 4 fields) with decay and liquidity risk control."
                        )
                        pr = req(sess, "PATCH", f"{BASE}/alphas/{aid}", json={"tags": ["PowerPoolSelected"], "regular": {"description": desc}})
                        sr = req(sess, "POST", f"{BASE}/alphas/{aid}/submit")
                        print(f"  [SUB] {aid} PATCH={pr.status_code if pr else None} SUBMIT={sr.status_code if sr else None}", flush=True)
                        if sr and sr.status_code in (200, 201, 202):
                            for k in range(30):
                                time.sleep(5)
                                a2 = req(sess, "GET", f"{BASE}/alphas/{aid}")
                                if a2 and a2.ok:
                                    j2 = a2.json()
                                    if j2.get("stage") == "OS" and j2.get("status") == "ACTIVE":
                                        cls = [c.get("id") for c in j2.get("classifications", [])]
                                        submitted.append(aid)
                                        print(f"  *** VERIFIED OS ACTIVE {aid} ({region}) tags={j2.get('tags')} cls={cls} today={count_today(sess)}/4 ***", flush=True)
                                        done_flag.set()
                                        return
                                if k >= 2:
                                    gs = req(sess, "GET", f"{BASE}/alphas/{aid}/submit")
                                    if gs and gs.status_code == 403:
                                        chks = gs.json().get("is", {}).get("checks", []) if gs.text.strip().startswith("{") else []
                                        bad = [(c["name"], c.get("value"), c.get("limit")) for c in chks if c.get("result") == "FAIL"]
                                        print(f"  [403 FAIL] {aid}: {bad}", flush=True)
                                        return
                return
        time.sleep(3)

def make_sim(expr, region="ASI", universe="MINVOL1M", neu="SUBINDUSTRY", decay=2):
    return {
        "type": "REGULAR",
        "settings": {
            "instrumentType": "EQUITY",
            "region": region,
            "universe": universe,
            "delay": 1,
            "decay": decay,
            "neutralization": neu,
            "truncation": 0.08,
            "pasteurization": "ON",
            "unitHandling": "VERIFY",
            "nanHandling": "ON",
            "maxTrade": "OFF",
            "language": "FASTEXPR",
            "visualization": False,
        },
        "regular": expr,
    }

batches = [
    ("ASI_cnn_2y_boost", [
        make_sim("group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 20), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 20), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 60), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 60), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_rank(img_feat1_malta_star2_asi_d1, 60), subindustry) + group_rank(ts_rank(imgfeat_asi_eqstar5f2d1, 60), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_mean(img_feat1_malta_star2_asi_d1, 5), subindustry) + group_rank(ts_mean(imgfeat_asi_eqstar5f2d1, 5), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(img_feat1_malta_star2_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry), -1)", neu="SUBINDUSTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.45, group_rank(img_feat1_malta_star2_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry), -1)", neu="COUNTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(imgfeat_asi_eqstar2b2d1f3, industry) + group_rank(img_feat1_malta_star2_asi_d1, industry), -1)", neu="COUNTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.40, group_rank(img_feat1_malta_star2_asi_d1, sector) + group_rank(imgfeat_asi_eqstar5f2d1, sector), -1)", neu="SECTOR", decay=2),
        make_sim("group_rank(ts_mean(imgfeat_asi_eqstar2b2d1f3, 5), industry) + group_rank(ts_mean(img_feat1_malta_star2_asi_d1, 5), industry)", neu="COUNTRY", decay=2),
        make_sim("group_rank(ts_zscore(imgfeat_asi_eqstar2b2d1f3, 20), industry) + group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 20), industry)", neu="COUNTRY", decay=2),
    ]),
    ("ASI_cnn_combo_tw", [
        make_sim("trade_when(rank(adv20) > 0.40, group_rank(img_feat2_malta_star2b1_asi_d1, subindustry) + group_rank(img_feat2_malta_star3b1_asi_d1, subindustry), -1)", neu="SUBINDUSTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.40, group_rank(img_feat2_malta_star2b1_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry), -1)", neu="SUBINDUSTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.40, group_rank(img_feat1_malta_star4_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry), -1)", neu="SUBINDUSTRY", decay=2),
        make_sim("trade_when(rank(adv20) > 0.40, group_rank(img_feat1_malta_star4_asi_d1, industry) + group_rank(img_feat1_malta_star2_asi_d1, industry), -1)", neu="COUNTRY", decay=2),
        make_sim("group_rank(img_feat1_malta_star4_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(img_feat1_malta_star4_asi_d1, industry) + group_rank(img_feat1_malta_star2_asi_d1, industry)", neu="COUNTRY", decay=2),
        make_sim("group_rank(img_feat2_malta_star2b1_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_zscore(img_feat2_malta_star2b1_asi_d1, 20), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 20), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_zscore(img_feat1_malta_star4_asi_d1, 40), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 40), subindustry)", neu="SUBINDUSTRY", decay=2),
        make_sim("group_rank(ts_zscore(img_feat2_malta_star3b1_asi_d1, 20), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 20), subindustry)", neu="SUBINDUSTRY", decay=2),
    ]),
    ("USA_anl44_opt_tsrank", [
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 252), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 252), sector), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 378), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 378), sector), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.5)", "USA", "TOP3000", "INDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.5)", "USA", "TOP3000", "SECTOR", 8),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), industry) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), industry), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 8),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), subindustry), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 8),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 12),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.5)", "USA", "TOP3000", "MARKET", 5),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 1.5)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_rank(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_rank(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.7)", "USA", "TOP3000", "SUBINDUSTRY", 2),
    ]),
]

def run_batch(name, payload):
    sess = make_sess()
    if done_flag.is_set() or count_today(sess) >= 4:
        done_flag.set()
        return
    r = req(sess, "POST", f"{BASE}/simulations", json=payload)
    loc = r.headers.get("Location") if r else None
    print(f"[{name}] POST={r.status_code if r else None} loc={loc}", flush=True)
    if not loc:
        if r: print(f"[{name}] ERR={r.text[:250]}", flush=True)
        return
    for _ in range(180):
        if done_flag.is_set():
            return
        time.sleep(8)
        pr = req(sess, "GET", loc)
        if not pr or not pr.ok:
            continue
        d = pr.json()
        st = d.get("status")
        if st in ("COMPLETE", "ERROR", "WARNING", "FAILED"):
            children = d.get("children", [])
            print(f"[{name}] DONE status={st} children={len(children)}", flush=True)
            cands = []
            for cid in children:
                cr = req(sess, "GET", f"{BASE}/simulations/{cid}")
                if not cr or not cr.ok:
                    continue
                aid = cr.json().get("alpha")
                if not aid:
                    continue
                ar = req(sess, "GET", f"{BASE}/alphas/{aid}")
                if not ar or not ar.ok:
                    continue
                a = ar.json()
                is_ = a.get("is", {})
                ops = a.get("regular", {}).get("operatorCount") or 99
                checks = {c["name"]: c for c in is_.get("checks", []) if "name" in c}
                fails = [k for k, v in checks.items() if v.get("result") == "FAIL"]
                y2 = checks.get("LOW_2Y_SHARPE", {}).get("value")
                print(f"  [{name}] {aid} | Sh={is_.get('sharpe')} Fit={is_.get('fitness')} TO={is_.get('turnover')} Ops={ops} fails={fails} 2Y={y2}", flush=True)
                if not fails and ops <= 8 and (is_.get("sharpe") or 0) >= 1.58 and (is_.get("fitness") or 0) >= 1.0:
                    cands.append((is_.get("sharpe") or 0, aid))
            cands.sort(reverse=True)
            for _, aid in cands:
                if done_flag.is_set() or count_today(sess) >= 4:
                    done_flag.set()
                    return
                try_submit(sess, aid, name)
            return

threads = [threading.Thread(target=run_batch, args=(n, p)) for n, p in batches]
for t in threads: t.start()
for t in threads: t.join()
sess = make_sess()
print(f"\n=== SLOT 4 FINAL DONE: {count_today(sess)}/4 FOR {TODAY} | SUBMITTED: {submitted} ===", flush=True)
