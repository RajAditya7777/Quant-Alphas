import requests, time, json, threading

token = open("brain_token.txt").read().strip()
BASE = "https://api.worldquantbrain.com"
TODAY = "2026-12-28"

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
submitted_ids = set()
checked_ids = set()

def count_today_os(sess):
    r = req(sess, "GET", f"{BASE}/users/self/alphas?stage=OS&limit=10&order=-dateSubmitted")
    if not r or not r.ok:
        return 0
    return sum(1 for a in r.json().get("results", []) if str(a.get("dateSubmitted", "")).startswith(TODAY))

def try_check_and_submit(sess, aid, lbl):
    with submit_lock:
        if aid in checked_ids:
            return False
        checked_ids.add(aid)
        if count_today_os(sess) >= 4:
            print(f"[DONE] Already 4/4 OS for {TODAY}!", flush=True)
            return True

    ar = req(sess, "GET", f"{BASE}/alphas/{aid}")
    if not ar or not ar.ok:
        return False
    a = ar.json()
    if a.get("stage") == "OS":
        return False
    is_ = a.get("is", {})
    reg = a.get("regular", {})
    s = a.get("settings", {})
    ops = reg.get("operatorCount") or 99
    if ops > 8:
        return False
    checks = {c["name"]: c for c in is_.get("checks", []) if "name" in c}
    fails = [k for k, v in checks.items() if v.get("result") == "FAIL"]
    if fails:
        return False
    sh = is_.get("sharpe") or 0
    fit = is_.get("fitness") or 0
    if sh < 1.58 or fit < 1.0:
        return False

    print(f"[CAND] {lbl} {aid} ({s.get('region')}/{s.get('neutralization')}/d{s.get('decay')}) Sh={sh} Fit={fit} TO={is_.get('turnover')} Ops={ops}", flush=True)
    for _ in range(18):
        cr = req(sess, "GET", f"{BASE}/alphas/{aid}/check")
        if cr and cr.status_code == 200 and cr.text.strip():
            dc = cr.json()
            cl = dc.get("is", {}).get("checks", []) or dc.get("checks", [])
            bn = {c["name"]: c for c in cl if "name" in c}
            rs = bn.get("REGULAR_SUBMISSION", {})
            sc = bn.get("SELF_CORRELATION", {})
            pc = bn.get("PROD_CORRELATION", {})
            pp = bn.get("POWER_POOL_CORRELATION", {})
            y2 = bn.get("LOW_2Y_SHARPE", {})
            if rs.get("result") == "FAIL":
                print(f"  [STOP] {aid} REGULAR_SUBMISSION FAIL", flush=True)
                return False
            if sc.get("result") not in (None, "PENDING") and (sc.get("result") == "FAIL" or pc.get("result") not in (None, "PENDING")):
                print(f"  [CHK] {aid}: SELF={sc.get('result')}({sc.get('value')}) PROD={pc.get('result')}({pc.get('value')}) PP={pp.get('result')}({pp.get('value')}) 2Y={y2.get('result')}({y2.get('value')})", flush=True)
                if sc.get("result") == "PASS" and pc.get("result") == "PASS" and y2.get("result") != "FAIL":
                    with submit_lock:
                        cnt = count_today_os(sess)
                        if cnt >= 4:
                            return True
                        region = s.get("region", "ASI")
                        univ = s.get("universe", "MINVOL1M")
                        desc = (
                            f"Idea: Capture cross-sectional equity alpha in {region} {univ} using orthogonal {lbl} signals.\n"
                            f"Rationale for data used: High-coverage {region} {univ} factors selected for low production and self correlation (< 0.70).\n"
                            f"Rationale for operators used: Applies compact cross-sectional ranking/z-scoring (<= 8 operators, <= 4 fields) with decay risk control."
                        )
                        pr = req(sess, "PATCH", f"{BASE}/alphas/{aid}", json={"tags": ["PowerPoolSelected"], "regular": {"description": desc}})
                        print(f"  [PATCH] {aid}: {pr.status_code if pr else None}", flush=True)
                        sr = req(sess, "POST", f"{BASE}/alphas/{aid}/submit")
                        print(f"  [SUBMIT] {aid}: {sr.status_code if sr else None}", flush=True)
                        if sr and sr.status_code in (200, 201, 202):
                            for k in range(30):
                                time.sleep(5)
                                ar2 = req(sess, "GET", f"{BASE}/alphas/{aid}")
                                if ar2 and ar2.ok:
                                    j2 = ar2.json()
                                    if j2.get("stage") == "OS" and j2.get("status") == "ACTIVE":
                                        cls = [c.get("id") for c in j2.get("classifications", [])]
                                        submitted_ids.add(aid)
                                        print(f"  *** VERIFIED OS ACTIVE {aid} ({region}) tags={j2.get('tags')} cls={cls} today={count_today_os(sess)}/4 ***", flush=True)
                                        return True
                                if k >= 2:
                                    gs = req(sess, "GET", f"{BASE}/alphas/{aid}/submit")
                                    if gs and gs.status_code == 403:
                                        try:
                                            chks = gs.json().get("is", {}).get("checks", [])
                                            bad = [(c["name"], c.get("value"), c.get("limit")) for c in chks if c.get("result") == "FAIL"]
                                            print(f"  [403 FAIL] {aid}: {bad}", flush=True)
                                        except Exception:
                                            print(f"  [403] {aid}: {gs.text[:250]}", flush=True)
                                        return False
                            print(f"  [WAIT_TIMEOUT] {aid}", flush=True)
                return False
        time.sleep(3)
    print(f"  [CHK_TIMEOUT] {aid}", flush=True)
    return False

def wait_sim_and_process(name, loc):
    sess = make_sess()
    print(f"[{name}] Polling {loc}", flush=True)
    for i in range(180):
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
                reg = a.get("regular", {})
                ops = reg.get("operatorCount") or 99
                checks = {c["name"]: c for c in is_.get("checks", []) if "name" in c}
                fails = [k for k, v in checks.items() if v.get("result") == "FAIL"]
                y2 = checks.get("LOW_2Y_SHARPE", {})
                print(f"  [{name}] {aid} | Sh={is_.get('sharpe')} Fit={is_.get('fitness')} TO={is_.get('turnover')} Ops={ops} fails={fails} 2Y={y2.get('value')} | {reg.get('code','')[:75]}", flush=True)
                if not fails and ops <= 8 and (is_.get("sharpe") or 0) >= 1.58 and (is_.get("fitness") or 0) >= 1.0:
                    cands.append((is_.get("sharpe") or 0, aid))
            cands.sort(reverse=True)
            for _, aid in cands:
                if count_today_os(sess) >= 4:
                    return
                try_check_and_submit(sess, aid, name)
            return
    print(f"[{name}] POLL TIMEOUT", flush=True)

def make_sim(expr, region="ASI", universe="MINVOL1M", neu="SUBINDUSTRY", decay=4):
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

def launch_and_process(name, payload):
    sess = make_sess()
    if count_today_os(sess) >= 4:
        print(f"[{name}] SKIP (already 4/4)", flush=True)
        return
    r = req(sess, "POST", f"{BASE}/simulations", json=payload)
    loc = r.headers.get("Location") if r else None
    print(f"[{name}] POST: {r.status_code if r else None} loc={loc}", flush=True)
    if not loc:
        if r: print(f"[{name}] ERR: {r.text[:250]}", flush=True)
        return
    wait_sim_and_process(name, loc)

# Queued high-probability rescue batches (run as soon as initial 3 slots finish!)
next_batches = [
    ("tuned_usa_RR93E9pd", [
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 252), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 252), subindustry), 0.5)", "USA", "TOP3000", "INDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 378), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 378), subindustry), 0.5)", "USA", "TOP3000", "INDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 252), subindustry), 0.5)", "USA", "TOP3000", "INDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), subindustry), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), subindustry), 0.5)", "USA", "TOP3000", "SECTOR", 8),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), subindustry), 0.7)", "USA", "TOP3000", "INDUSTRY", 2),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), subindustry), 1.5)", "USA", "TOP3000", "INDUSTRY", 5),
        make_sim("group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 252), subindustry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 252), subindustry)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), sector) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), sector), 0.5)", "USA", "TOP3000", "SUBINDUSTRY", 5),
        make_sim("signed_power(group_zscore(ts_zscore(anl44_eps_gaap_best_eeps_nxt_yr, 504), industry) + group_zscore(ts_zscore(atm_call_option_premium_value / atm_call_option_strike_level_2, 504), industry), 0.5)", "USA", "TOP3000", "MARKET", 5),
    ]),
    ("tuned_asi_xA2eWQLm", [
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 15), industry), -1)", "ASI", "MINVOL1M", "COUNTRY", 1),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 20), subindustry), -1)", "ASI", "MINVOL1M", "COUNTRY", 1),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), sector), -1)", "ASI", "MINVOL1M", "COUNTRY", 2),
        make_sim("trade_when(rank(adv20) > 0.50, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), subindustry), -1)", "ASI", "MINVOL1M", "COUNTRY", 2),
        make_sim("trade_when(rank(adv20) > 0.60, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), industry), -1)", "ASI", "MINVOL1M", "COUNTRY", 4),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 90), industry), -1)", "ASI", "MINVOL1M", "COUNTRY", 4),
        make_sim("trade_when(rank(adv20) > 0.35, group_rank(ts_rank(probability_label4_5quantile_5day_ohlcv_2, 40), subindustry), -1)", "ASI", "MINVOL1M", "COUNTRY", 2),
        make_sim("trade_when(rank(adv20) > 0.45, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), industry), -1)", "ASI", "MINVOL1M", "SUBINDUSTRY", 2),
        make_sim("trade_when(rank(adv20) > 0.45, group_rank(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), industry), -1)", "ASI", "MINVOL1M", "SECTOR", 2),
        make_sim("trade_when(rank(adv20) > 0.35, group_zscore(ts_zscore(probability_label4_5quantile_5day_ohlcv_2, 40), subindustry), -1)", "ASI", "MINVOL1M", "COUNTRY", 2),
    ]),
    ("tuned_asi_cnn_pairs", [
        make_sim("group_rank(img_feat1_malta_star2_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 1),
        make_sim("group_rank(img_feat1_malta_star2_asi_d1, subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry)", "ASI", "MINVOL1M", "COUNTRY", 1),
        make_sim("group_rank(img_feat1_malta_star2_asi_d1, industry) + group_rank(imgfeat_asi_eqstar5f2d1, industry)", "ASI", "MINVOL1M", "INDUSTRY", 1),
        make_sim("group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 20), subindustry) + group_rank(imgfeat_asi_eqstar5f2d1, subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 1),
        make_sim("group_rank(img_feat1_malta_star2_asi_d1, subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 20), subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 1),
        make_sim("group_rank(ts_mean(img_feat1_malta_star2_asi_d1, 3), subindustry) + group_rank(ts_mean(imgfeat_asi_eqstar5f2d1, 3), subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 1),
        make_sim("group_rank(imgfeat_asi_eqstar2b2d1f3, industry) + group_rank(img_feat1_malta_star2_asi_d1, industry)", "ASI", "MINVOL1M", "COUNTRY", 1),
        make_sim("group_rank(imgfeat_asi_eqstar2b2d1f3, subindustry) + group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 20), subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 1),
        make_sim("group_rank(img_feat1_malta_star2_asi_d1, sector) + group_rank(imgfeat_asi_eqstar5f2d1, sector)", "ASI", "MINVOL1M", "SECTOR", 1),
        make_sim("group_rank(ts_zscore(img_feat1_malta_star2_asi_d1, 40), subindustry) + group_rank(ts_zscore(imgfeat_asi_eqstar5f2d1, 40), subindustry)", "ASI", "MINVOL1M", "SUBINDUSTRY", 2),
    ]),
]

# Queue of slots: first finish existing 3, then each worker pulls next_batches!
batch_queue = list(next_batches)
q_lock = threading.Lock()

def worker(init_name, init_loc):
    wait_sim_and_process(init_name, init_loc)
    while True:
        with q_lock:
            if not batch_queue:
                return
            name, payload = batch_queue.pop(0)
        launch_and_process(name, payload)

threads = [
    threading.Thread(target=worker, args=("predictive_starmine", "https://api.worldquantbrain.com/simulations/3nvIjOaQZ4zwb0hRmqliToA")),
    threading.Thread(target=worker, args=("pattern_scores", "https://api.worldquantbrain.com/simulations/2EQ77B4xz4BYcoKO9FN0OxF")),
    threading.Thread(target=worker, args=("batch3_mix", "https://api.worldquantbrain.com/simulations/fqVshfAY4ugclZ13bbBI0ep")),
]
for t in threads: t.start()
for t in threads: t.join()

sess = make_sess()
print(f"\n=== RESCUE COMPLETE. OS COUNT FOR {TODAY}: {count_today_os(sess)}/4 | NEWLY SUBMITTED: {sorted(submitted_ids)} ===", flush=True)
