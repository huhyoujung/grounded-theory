#!/usr/bin/env python3
"""Grounded-theory style coding of posts and comments with Claude.

Stages (each one resumes where it stopped):
  init DIR                      write a study.json template
  check DIR                     validate the corpus and estimate cost and time
  code DIR                      open coding: a short code for every meaningful unit
  group DIR                     constant comparison: codes into groups (with a saturation log)
  merge DIR                     merge groups that are split too finely
  categorize DIR                groups into categories
  apply DIR --codebook PATH     fit a new corpus to an existing codebook, collect what does not fit
  report DIR [--compare DIR2]   counts by category, period, speaker and reply pattern
  export DIR                    write codebook.json (names and definitions only, no quotes)
  demo DIR                      run everything on the two made-up example marathons (about a minute, a few cents)

Every model call is `claude -p` with tools disabled, so it runs on your own Claude Code login.
Standard library only.
"""
import argparse, collections, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS = os.path.join(os.path.dirname(HERE), "prompts")

# Rough rates, measured with Sonnet on a forum corpus.
# Costs are API list-price equivalents as reported by `claude -p`. On a subscription they are not billed;
# the same work counts against your plan's usage limits instead.
USD_PER_MTOK_CODE = 16.2       # open coding, per million corpus tokens
UNITS_PER_TEXT = 0.6           # coded units per post or reply (the rest is skipped as chatter)
USD_PER_UNIT_GROUP = 0.0013    # grouping or fitting one unit against a list of ~350 groups
SEC_PER_MTOK_CODE = 7000       # serial seconds of coding per million corpus tokens
# Tokens per character: Korean, Japanese and Chinese about 1, other scripts about 0.3.
TOK_PER_CHAR_CJK = 0.96
TOK_PER_CHAR_OTHER = 0.3
CJK = __import__("re").compile(r"[\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff]")

def est_tokens(text):
    n = len(CJK.findall(text))
    return n * TOK_PER_CHAR_CJK + (len(text) - n) * TOK_PER_CHAR_OTHER

class LimitHit(Exception): pass
STOP = threading.Event()
RUN = {"usd": 0.0}

DEFAULTS = {
    "question": "",
    "context": "",
    "language": "the same language as the corpus",
    "corpus": "corpus.jsonl",
    "periods": [],
    "keep_distinct": "",
    "model": "sonnet",
    "model_large": "opus",
    "effort": "medium",
    "workers": 4,
    "batch_chars": 16000,
    "chunk_units": 150,
    "seed_fraction": 0.25,
    "seed_min_units": 3000,
    "group_target": [250, 350],
    "category_target": [20, 30],
}

# ---------------------------------------------------------------- helpers

ARGS = {}

def load_study(d):
    p = os.path.join(d, "study.json")
    if not os.path.exists(p):
        sys.exit(f"No study.json in {d}. Run: gt.py init {d}")
    s = dict(DEFAULTS); s.update(json.load(open(p, encoding="utf-8")))
    if ARGS.get("workers"): s["workers"] = ARGS["workers"]
    s["_budget"] = ARGS.get("budget") or 0; s["_wait_min"] = ARGS.get("wait_on_limit") or 0
    s["_dir"] = d; s["_work"] = os.path.join(d, "work"); os.makedirs(s["_work"], exist_ok=True)
    return s

def W(s, *p): return os.path.join(s["_work"], *p)

def jload(p, default=None):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default

def jsave(p, obj):
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)

LOCK = threading.RLock()

def log(s, *x):
    line = time.strftime("%H:%M:%S ") + " ".join(str(i) for i in x)
    print(line, flush=True)
    with LOCK, open(W(s, "run.log"), "a", encoding="utf-8") as f: f.write(line + "\n")

def prompt(name, s, **extra):
    t = open(os.path.join(PROMPTS, name + ".md"), encoding="utf-8").read()
    vals = {"question": s["question"], "context": s["context"] or "(none given)", "language": s["language"],
            "keep_distinct": s["keep_distinct"] or "(none given)"}
    vals.update(extra)
    for k, v in vals.items(): t = t.replace("{{" + k + "}}", str(v))
    return t

def add_cost(s, stage, usd):
    with LOCK, open(W(s, "costs.jsonl"), "a") as f: f.write(json.dumps({"stage": stage, "usd": usd or 0, "t": time.time()}) + "\n")

def _limit_text(t):
    t = (t or "").lower()
    return "usage limit" in t or "hit your" in t or "rate limit" in t or ("limit" in t and "reset" in t)

def ask(s, system, user, model=None, effort=None, stage="", timeout=2400):
    """One stateless call. Returns parsed JSON (the outermost {...}), or None after three tries or when stopped."""
    while True:
        if STOP.is_set(): return None
        try:
            return _ask(s, system, user, model, effort, stage, timeout)
        except LimitHit as e:
            wait = s.get("_wait_min") or 0
            if not wait:
                if not STOP.is_set(): log(s, f"Usage limit reached: {str(e)[:200]}")
                STOP.set(); return None
            log(s, f"Usage limit reached. Waiting {wait} min, then trying again. ({str(e)[:120]})")
            time.sleep(wait * 60)

def _ask(s, system, user, model, effort, stage, timeout):
    model = model or s["model"]; effort = effort or s["effort"]
    cmd = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--setting-sources", "", "--system-prompt", system,
           "--effort", effort, "--output-format", "json"]
    for attempt in (1, 2, 3):
        try:
            p = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=timeout,
                               cwd=os.environ.get("GT_CWD", "/tmp"))
            try:
                ev = json.loads(p.stdout)
            except ValueError:
                if _limit_text(p.stdout + p.stderr): raise LimitHit((p.stdout + p.stderr).strip())
                raise
            res = next(e for e in (ev if isinstance(ev, list) else [ev]) if e.get("type") == "result")
            if res.get("is_error"):
                msg = str(res.get("result"))[:300]
                if _limit_text(msg): raise LimitHit(msg)
                raise RuntimeError(msg)
            usd = res.get("total_cost_usd") or 0
            add_cost(s, stage, usd)
            with LOCK:
                RUN["usd"] += usd
                if s.get("_budget") and RUN["usd"] >= s["_budget"] and not STOP.is_set():
                    STOP.set(); log(s, f"Budget of ${s['_budget']} reached for this run (${RUN['usd']:.2f}). Stopping after calls in flight.")
            t = re.sub(r"^```(?:json)?\s*|\s*```$", "", res["result"].strip())
            return json.loads(t[t.index("{"):t.rindex("}") + 1])
        except LimitHit:
            raise
        except Exception as e:
            log(s, f"retry {stage} {attempt}:", type(e).__name__, str(e)[:160]); time.sleep(15 * attempt)
    return None

def period_of(s, date):
    if not s["periods"]: return "all"
    d = (date or "")[:10]
    for p in s["periods"]:
        if p["from"] <= d <= p["to"]: return p["name"]
    return None

def read_corpus(s):
    path = s["corpus"] if os.path.isabs(s["corpus"]) else os.path.join(s["_dir"], s["corpus"])
    docs, bad = [], 0
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if not line.strip(): continue
        try:
            r = json.loads(line); assert "id" in r and "body" in r
        except Exception:
            bad += 1; continue
        r["id"] = str(r["id"]); r.setdefault("replies", []); r["_period"] = period_of(s, r.get("date"))
        docs.append(r)
    return docs, bad

def render(doc, n, total):
    out = [f"===== DOC {doc['id']} ({n}/{total}) | date {doc.get('date', '?')} ====="]
    if doc.get("title"): out.append(f"Title: {doc['title']}")
    if doc.get("author"): out.append(f"Author: {doc['author']}")
    out += ["", doc["body"].strip(), ""]
    if doc["replies"]:
        out.append(f"Replies ({len(doc['replies'])}):")
        for r in doc["replies"]:
            who = (r.get("author") or "anon") + (" [OP]" if r.get("op") else "")
            out.append(("  └ " if r.get("depth", 0) else "") + f"{who}: {r['body'].strip()}")
    return "\n".join(out) + "\n"

norm = lambda t: re.sub(r"\s+", "", t or "")

def units_of(s):
    """All usable coded units, sorted by date. Each has a stable key `k`."""
    meta = jload(W(s, "docs.json"), {})
    us = []
    for f in sorted(os.listdir(W(s, "coded"))) if os.path.isdir(W(s, "coded")) else []:
        for t in jload(W(s, "coded", f))["docs"]:
            m = meta.get(str(t["id"]))
            if not m or not t.get("about"): continue
            for i, u in enumerate(t.get("units", [])):
                if not u.get("code") or u["code"] == "?" or not u.get("ok", True): continue
                us.append({"k": f"{t['id']}#{i}", "doc": str(t["id"]), "who": u.get("who", "reply"), "q": u.get("quote", ""),
                           "c": u["code"], "d": m["date"], "p": m["period"]})
    us.sort(key=lambda u: (u["d"], u["doc"], u["k"]))
    return us

def stopped(s):
    if STOP.is_set():
        log(s, "Stopped early. Finished work is saved. Run the same command again to continue.")
        sys.exit(3)

def unit_line(j, u): return f"{j}\t{u['who']}\t{u['q']}\t{u['c']}"

# ---------------------------------------------------------------- init / check

def cmd_init(a):
    os.makedirs(a.dir, exist_ok=True)
    p = os.path.join(a.dir, "study.json")
    if os.path.exists(p): sys.exit(f"{p} already exists")
    tpl = {k: v for k, v in DEFAULTS.items()}
    tpl["question"] = "What do people in this community ask and tell each other about X, and how does it change over time?"
    tpl["context"] = "Where the texts come from, what the event or product is, dates, nicknames and slang a reader needs."
    tpl["periods"] = [{"name": "1 before", "from": "2026-01-01", "to": "2026-02-28"},
                      {"name": "2 during", "from": "2026-03-01", "to": "2026-03-01"},
                      {"name": "3 after", "from": "2026-03-02", "to": "2026-04-30"}]
    jsave(p, tpl)
    print(f"Wrote {p}. Edit it, put corpus.jsonl next to it, then run: gt.py check {a.dir}")

def cmd_check(a):
    s = load_study(a.dir)
    if not s["question"].strip(): sys.exit("study.json: question is empty")
    docs, bad = read_corpus(s)
    out = [d for d in docs if d["_period"] is None]
    keep = [d for d in docs if d["_period"] is not None]
    texts = [render(d, 1, 1) for d in keep]
    chars = sum(len(t) for t in texts); toks = sum(est_tokens(t) for t in texts)
    reps = sum(len(d["replies"]) for d in keep)
    units = (len(keep) + reps) * UNITS_PER_TEXT
    print(f"documents: {len(docs)} (unreadable lines {bad}, outside every period {len(out)})")
    print(f"to code: {len(keep)} documents, {reps} replies, {chars:,} characters, about {toks:,.0f} tokens")
    if s["periods"]:
        c = collections.Counter(d["_period"] for d in keep)
        for p in s["periods"]: print(f"  {p['name']}: {c[p['name']]}")
    code_usd = toks / 1e6 * USD_PER_MTOK_CODE
    grp_usd = units * USD_PER_UNIT_GROUP
    hours = toks / 1e6 * SEC_PER_MTOK_CODE / 3600 / max(1, s["workers"])
    print("estimate (rough; scaled by tokens):")
    print(f"  coding    ~${code_usd:,.0f}, ~{hours:.1f} h with {s['workers']} workers")
    print(f"  grouping  ~${grp_usd:,.0f}  (about {units:,.0f} units)")
    print(f"  merge and categorize  a few dollars on {s['model_large']}")
    print(f"  total     ~${code_usd + grp_usd + 3:,.0f}")
    print("")
    print("API key: these are dollars you will be billed.")
    print("Subscription (Pro, Max, Team): you are not billed per call, but the same work uses your plan's")
    print("  usage limits, which you share with everything else you do in Claude. Large runs can take several")
    print("  limit windows. Options: --budget USD to stop early, --workers 1 or 2 to go slower,")
    print("  --wait-on-limit MIN to pause at a limit and continue by itself. Finished work is always kept.")

# ---------------------------------------------------------------- code

def cmd_code(a):
    s = load_study(a.dir)
    docs, _ = read_corpus(s)
    docs = [d for d in docs if d["_period"] is not None]
    docs.sort(key=lambda d: (d.get("date") or "", d["id"]))
    jsave(W(s, "docs.json"), {d["id"]: {"date": d.get("date") or "", "period": d["_period"], "author": d.get("author"),
                                         "replies": [r.get("author") for r in d["replies"]]} for d in docs})
    os.makedirs(W(s, "coded"), exist_ok=True)
    batches, cur, size = [], [], 0
    for d in docs:
        n = len(render(d, 1, 1))
        if cur and size + n > s["batch_chars"]: batches.append(cur); cur, size = [], 0
        cur.append(d); size += n
    if cur: batches.append(cur)
    system = prompt("code", s)
    todo = [(i, b) for i, b in enumerate(batches, 1) if not os.path.exists(W(s, "coded", f"b{i:05d}.json"))]
    if a.limit: todo = todo[:a.limit]
    log(s, f"code: {len(batches)} batches, {len(todo)} to do, model {s['model']}, workers {s['workers']}")

    def one(item):
        i, b = item
        txt = "".join(render(d, n, len(b)) for n, d in enumerate(b, 1))
        ids = {d["id"] for d in b}; src = {d["id"]: norm(render(d, 1, 1)) for d in b}
        for attempt in (1, 2):
            r = ask(s, system, f"Code these {len(b)} documents.\n\n{txt}", stage="code")
            if r is None:
                if not STOP.is_set(): log(s, f"gave up b{i:05d}")
                return
            got = {str(x.get("id")) for x in r.get("docs", [])}
            if got - ids or (len(ids - got) > 2) or (ids - got and attempt == 1):
                log(s, f"b{i:05d} id mismatch, missing {sorted(ids - got)[:3]} extra {sorted(got - ids)[:3]}"); continue
            break
        for x in r["docs"]: x["id"] = str(x["id"])
        for mid in ids - got: r["docs"].append({"id": mid, "about": False, "units": [], "missing": True})
        n = badq = 0
        for x in r["docs"]:
            for u in x.get("units", []):
                n += 1; u["ok"] = bool(u.get("quote")) and norm(u["quote"]) in src.get(x["id"], ""); badq += not u["ok"]
        jsave(W(s, "coded", f"b{i:05d}.json"), r)
        log(s, f"coded b{i:05d}: {n} units, {badq} quotes not found in source")

    with ThreadPoolExecutor(s["workers"]) as ex: list(ex.map(one, todo))
    left = sum(1 for i in range(1, len(batches) + 1) if not os.path.exists(W(s, "coded", f"b{i:05d}.json")))
    log(s, f"code {'stopped' if STOP.is_set() else 'done'}. batches left: {left}")
    stopped(s)

# ---------------------------------------------------------------- group

def _seq(s, st, units, label):
    """Sequential constant comparison: grows st['groups']."""
    system = prompt("group", s)
    for i in range(0, len(units), s["chunk_units"]):
        ch = units[i:i + s["chunk_units"]]
        gl = "\n".join(f"{g['id']} {g['name']}: {g['def']}" for g in st["groups"]) or "(none yet)"
        r = ask(s, system, f"## Groups so far ({len(st['groups'])})\n\n{gl}\n\n## Codes to group ({len(ch)})\n\n" +
                "\n".join(unit_line(j, u) for j, u in enumerate(ch, 1)), stage="group")
        if r is None:
            if not STOP.is_set(): log(s, "group: gave up a chunk; run again to retry")
            return False
        idmap = {}
        for g in r.get("new", []):
            gid = f"g{len(st['groups']) + 1}"; idmap[g["id"]] = gid
            st["groups"].append({"id": gid, "name": g["name"], "def": g.get("def", ""), "first": ch[0]["d"][:10]})
        valid = {g["id"] for g in st["groups"]} | {"x"}; ok = 0
        for j, gid in r.get("a", []):
            gid = idmap.get(gid, gid)
            if isinstance(j, int) and 1 <= j <= len(ch) and gid in valid:
                st["assign"][ch[j - 1]["k"]] = gid; st["pending"].pop(ch[j - 1]["k"], None); ok += 1
        st["saturation"].append({"phase": label, "from": ch[0]["d"][:10], "to": ch[-1]["d"][:10], "units": len(ch),
                                 "assigned": ok, "new_groups": len(r.get("new", [])), "groups": len(st["groups"])})
        jsave(W(s, "groups.json"), st)
        log(s, f"group {label}: {ch[0]['d'][:10]}..{ch[-1]['d'][:10]} +{len(r.get('new', []))} new, total {len(st['groups'])}")
    return True

def _frozen(s, st, units, groups, system, label, header):
    """Parallel fitting to a fixed list. Misfits go to st['pending'] with a proposed name."""
    valid = {g["id"] for g in groups} | {"x"}
    gl = "\n".join(f"{g['id']} {g['name']}: {g['def']}" for g in groups)
    chunks = [units[i:i + s["chunk_units"]] for i in range(0, len(units), s["chunk_units"])]

    def work(ch):
        r = ask(s, system, f"## {header} ({len(groups)})\n\n{gl}\n\n## Codes to place ({len(ch)})\n\n" +
                "\n".join(unit_line(j, u) for j, u in enumerate(ch, 1)), stage=label)
        if r is None: return
        news = {g["id"]: g for g in r.get("new", [])}; ok = nf = 0
        with LOCK:
            for j, gid in r.get("a", []):
                if not (isinstance(j, int) and 1 <= j <= len(ch)): continue
                k = ch[j - 1]["k"]
                if gid in valid: st["assign"][k] = gid; ok += 1
                elif gid in news: st["pending"][k] = {"name": news[gid]["name"], "def": news[gid].get("def", "")}; nf += 1
            st["fit_log"].append({"from": ch[0]["d"][:10], "to": ch[-1]["d"][:10], "period": ch[0]["p"], "units": len(ch), "fit": ok, "nofit": nf})
            jsave(W(s, "groups.json"), st)
        print(time.strftime("%H:%M:%S"), f"{label}: fit {ok}, no fit {nf}", flush=True)

    with ThreadPoolExecutor(s["workers"]) as ex: list(ex.map(work, chunks))

def cmd_group(a):
    s = load_study(a.dir)
    us = units_of(s)
    if not us: sys.exit("No coded units. Run code first.")
    st = jload(W(s, "groups.json"), {"groups": [], "assign": {}, "pending": {}, "saturation": [], "fit_log": []})
    todo = [u for u in us if u["k"] not in st["assign"]]
    n_seed = len(us) if len(us) < s["seed_min_units"] else int(len(us) * s["seed_fraction"])
    seed_left = [u for u in us[:n_seed] if u["k"] not in st["assign"]]
    log(s, f"group: {len(us)} units, {len(todo)} unassigned, seed {n_seed}")
    if seed_left and not _seq(s, st, seed_left, "seed"): return stopped(s)
    rest = [u for u in us[n_seed:] if u["k"] not in st["assign"] and u["k"] not in st["pending"]]
    if rest:
        st["frozen_at"] = len(st["groups"])
        _frozen(s, st, rest, list(st["groups"]), prompt("group_frozen", s), "fit", "Groups")
    if STOP.is_set(): return stopped(s)
    pend = [u for u in us if u["k"] in st["pending"] and u["k"] not in st["assign"]]
    if pend and not _seq(s, st, pend, "misfits"): return stopped(s)
    jsave(W(s, "groups.json"), st)
    c = collections.Counter(v for v in st["assign"].values() if v != "x")
    log(s, f"group done: {len(st['groups'])} groups, {sum(c.values())} units placed, {len(st['pending'])} still pending")

def cmd_merge(a):
    s = load_study(a.dir); st = jload(W(s, "groups.json"))
    if not st: sys.exit("Run group first.")
    lo, hi = s["group_target"]
    if len(st["groups"]) <= hi and not a.force: return print(f"{len(st['groups'])} groups, within target. Use --force to merge anyway.")
    cnt = collections.Counter(st["assign"].values())
    r = ask(s, prompt("merge", s, lo=lo, hi=hi), "\n".join(f"{g['id']}\t{cnt[g['id']]}\t{g['name']}\t{g['def']}" for g in st["groups"]),
            model=s["model_large"], stage="merge")
    if r is None: sys.exit("merge failed")
    mp = dict(r["map"]); old = {g["id"]: g for g in st["groups"]}; new, ren = [], {}
    for g in r["groups"]:
        mem = [o for o, m in mp.items() if m == g["id"] and o in old]
        if not mem: continue
        nid = f"h{len(new) + 1}"; ren[g["id"]] = nid
        new.append({"id": nid, "name": g["name"], "def": g.get("def", ""), "first": min(old[o].get("first", "") for o in mem), "merged_from": len(mem)})
    for o in old:
        if mp.get(o) not in ren:
            nid = f"h{len(new) + 1}"; mp[o] = "_" + o; ren["_" + o] = nid
            new.append(dict(old[o], id=nid, merged_from=1))
    jsave(W(s, "groups_before_merge.json"), st)
    st["assign"] = {k: (v if v == "x" else ren[mp[v]]) for k, v in st["assign"].items()}
    st["groups"] = new; jsave(W(s, "groups.json"), st)
    log(s, f"merge: {len(old)} -> {len(new)} groups (old list kept in groups_before_merge.json)")

def cmd_categorize(a):
    s = load_study(a.dir); st = jload(W(s, "groups.json"))
    if not st: sys.exit("Run group first.")
    lo, hi = s["category_target"]; cnt = collections.Counter(st["assign"].values())
    r = ask(s, prompt("categorize", s, lo=lo, hi=hi), "\n".join(f"{g['id']}\t{cnt[g['id']]}\t{g['name']}\t{g['def']}" for g in st["groups"]),
            model=s["model_large"], effort="high", stage="categorize")
    if r is None: sys.exit("categorize failed")
    mp = dict(r["map"]); ids = {c["id"] for c in r["categories"]}
    miss = [g["id"] for g in st["groups"] if mp.get(g["id"]) not in ids]
    jsave(W(s, "categories.json"), {"categories": r["categories"], "map": mp, "missing": miss})
    log(s, f"categorize: {len(r['categories'])} categories, {len(miss)} groups left out")

# ---------------------------------------------------------------- apply

def load_codebook(path):
    if os.path.isdir(path):
        st = jload(os.path.join(path, "work", "groups.json")); cat = jload(os.path.join(path, "work", "categories.json"))
        if not st or not cat: sys.exit(f"{path} has no finished groups and categories")
        return {"groups": [{"id": g["id"], "name": g["name"], "def": g["def"], "category": cat["map"].get(g["id"])} for g in st["groups"]],
                "categories": cat["categories"]}
    return jload(path)

def cmd_apply(a):
    s = load_study(a.dir); cb = load_codebook(a.codebook)
    us = units_of(s)
    if not us: sys.exit("No coded units. Run code first.")
    st = jload(W(s, "groups.json"), {"groups": [], "assign": {}, "pending": {}, "saturation": [], "fit_log": [], "codebook": a.codebook})
    st["groups"] = [dict(g) for g in cb["groups"]]
    todo = [u for u in us if u["k"] not in st["assign"] and u["k"] not in st["pending"]]
    log(s, f"apply: {len(us)} units, {len(todo)} to fit against {len(cb['groups'])} groups")
    if todo: _frozen(s, st, todo, cb["groups"], prompt("apply", s), "apply", "Groups from the earlier study")
    if STOP.is_set(): return stopped(s)
    # misfit names -> existing categories or new ones
    cnt = collections.Counter(v["name"] for v in st["pending"].values())
    dfn = {v["name"]: v.get("def", "") for v in st["pending"].values()}
    ng = jload(W(s, "newcats.json"), {"map": {}, "cats": [], "cost": 0})
    left = [n for n, _ in cnt.most_common() if n not in ng["map"]]
    system = prompt("apply_categories", s)
    for i in range(0, len(left), 250):
        ch = left[i:i + 250]
        cl = "\n".join(f"{c['id']} {c['name']}: {c['def']}" for c in cb["categories"] + ng["cats"])
        r = ask(s, system, f"## Categories\n\n{cl}\n\n## Group candidates ({len(ch)}, unit counts in brackets)\n\n" +
                "\n".join(f"{j}\t{n} ({cnt[n]}): {dfn[n]}" for j, n in enumerate(ch, 1)), stage="apply_categories")
        if r is None:
            if STOP.is_set(): return stopped(s)
            log(s, "apply: category step gave up a chunk; run again"); break
        have = {c["id"] for c in ng["cats"]}
        for c in r.get("newcats", []):
            if c.get("id", "").startswith("N") and c["id"] not in have: ng["cats"].append({"id": c["id"], "name": c["name"], "def": c.get("def", "")})
        valid = {c["id"] for c in cb["categories"] + ng["cats"]}
        for j, cid in r.get("map", []):
            if isinstance(j, int) and 1 <= j <= len(ch) and cid in valid: ng["map"][ch[j - 1]] = cid
        jsave(W(s, "newcats.json"), ng)
    # turn misfit names into groups so report can count them
    gid_of = {}
    for n in cnt:
        if n not in ng["map"]: continue
        gid = f"p{len(gid_of) + 1}"; gid_of[n] = gid
        st["groups"].append({"id": gid, "name": n, "def": dfn[n], "category": ng["map"][n], "new": True})
    for k, v in st["pending"].items():
        if v["name"] in gid_of: st["assign"][k] = gid_of[v["name"]]
    jsave(W(s, "groups.json"), st)
    cats = cb["categories"] + [dict(c, new=True) for c in ng["cats"]]
    jsave(W(s, "categories.json"), {"categories": cats, "map": {g["id"]: g.get("category") for g in st["groups"] if g.get("category")}, "missing": []})
    log(s, f"apply done: {len(ng['cats'])} new categories")

# ---------------------------------------------------------------- report

def stats(s):
    st = jload(W(s, "groups.json")); cat = jload(W(s, "categories.json"))
    if not st or not cat: sys.exit("Run group and categorize (or apply) first.")
    meta = jload(W(s, "docs.json"), {})
    us = units_of(s); gcat = cat["map"]; cname = {c["id"]: c["name"] for c in cat["categories"]}
    gname = {g["id"]: g["name"] for g in st["groups"]}
    newg = {g["id"] for g in st["groups"] if g.get("new")}; newc = {c["id"] for c in cat["categories"] if c.get("new")}
    for u in us:
        g = st["assign"].get(u["k"]); u["g"] = g if g and g != "x" else None; u["cat"] = gcat.get(u["g"]) if u["g"] else None
    inc = [u for u in us if u["cat"]]
    out = {"documents": len(meta), "documents_on_topic": len({u["doc"] for u in us}), "units": len(us),
           "units_in_categories": len(inc), "off_topic_units": sum(1 for u in us if st["assign"].get(u["k"]) == "x"),
           "unplaced_units": sum(1 for u in us if u["k"] not in st["assign"])}
    if st.get("codebook"):
        out["fit"] = {"existing_group": sum(1 for u in inc if u["g"] not in newg),
                      "new_group_existing_category": sum(1 for u in inc if u["g"] in newg and u["cat"] not in newc),
                      "new_category": sum(1 for u in inc if u["cat"] in newc)}
    c = collections.Counter(u["cat"] for u in inc)
    docs_with = collections.defaultdict(set)
    for u in inc: docs_with[u["cat"]].add(u["doc"])
    ndoc = max(1, len({u["doc"] for u in inc}))
    out["categories"] = [{"id": k, "name": cname.get(k, k), "new": k in newc, "share": n / len(inc), "units": n, "doc_share": len(docs_with[k]) / ndoc}
                         for k, n in c.most_common()]
    per = collections.defaultdict(list)
    for u in inc: per[u["p"]].append(u)
    order = [p["name"] for p in s["periods"]] or ["all"]
    out["periods"] = []
    for p in order:
        pu = per.get(p, []);
        if not pu: continue
        pc = collections.Counter(u["cat"] for u in pu); pd = len({u["doc"] for u in pu}); dw = collections.defaultdict(set)
        for u in pu: dw[u["cat"]].add(u["doc"])
        out["periods"].append({"period": p, "units": len(pu), "documents": pd,
                               "top": [{"id": k, "name": cname.get(k, k), "share": n / len(pu), "doc_share": len(dw[k]) / pd} for k, n in pc.most_common(8)]})
    # speakers
    sp = collections.defaultdict(collections.Counter)
    for u in inc: sp[u["cat"]][u["who"]] += 1
    out["speakers"] = {k: dict(v) for k, v in sp.items()}
    # reply patterns: group in the post -> group in replies of the same document
    by_doc = collections.defaultdict(lambda: {"post": set(), "reply": set()})
    for u in inc:
        by_doc[u["doc"]]["post" if u["who"] == "post" else "reply"].add(u["g"])
    post_n = collections.Counter(); pair_n = collections.Counter(); silent = collections.Counter()
    for d, x in by_doc.items():
        for g in x["post"]:
            post_n[g] += 1
            if not (meta.get(d) or {}).get("replies"): silent[g] += 1
            for h in x["reply"]: pair_n[(g, h)] += 1
    pairs = [{"post": gname.get(g, g), "reply": gname.get(h, h), "docs": n, "of_post_docs": n / post_n[g]}
             for (g, h), n in pair_n.items() if post_n[g] >= 20 and n >= 8]
    out["reply_patterns"] = sorted(pairs, key=lambda x: -x["of_post_docs"])[:25]
    cat_post = collections.defaultdict(lambda: [0, 0])
    for g, n in post_n.items():
        k = gcat.get(g)
        if k: cat_post[k][0] += n; cat_post[k][1] += silent[g]
    out["no_reply"] = [{"name": cname.get(k, k), "post_docs": v[0], "no_reply_share": v[1] / v[0]} for k, v in cat_post.items() if v[0] >= 20]
    out["saturation"] = st.get("saturation", [])
    authors = collections.Counter((m or {}).get("author") for m in meta.values() if (m or {}).get("author"))
    if authors:
        tot = sum(authors.values()); top = sorted(authors.values(), reverse=True)[:max(1, len(authors) // 10)]
        out["authors"] = {"distinct": len(authors), "top10pct_share_of_documents": sum(top) / tot}
    costs = collections.Counter()
    if os.path.exists(W(s, "costs.jsonl")):
        for l in open(W(s, "costs.jsonl")): x = json.loads(l); costs[x["stage"]] += x["usd"]
    out["cost_usd"] = {k: round(v, 2) for k, v in costs.items()}
    return out

def pct(x): return f"{100 * x:.1f}%"

def cmd_report(a):
    s = load_study(a.dir); r = stats(s); jsave(W(s, "stats.json"), r)
    other = stats(load_study(a.compare)) if a.compare else None
    L = [f"# Report: {os.path.basename(os.path.abspath(a.dir))}", "", f"Question: {s['question']}", "",
         "This file holds counts only. The story, the core category and what it means are for a person to write.", "",
         "## Corpus", "",
         f"- documents coded: {r['documents']}, on topic: {r['documents_on_topic']}",
         f"- coded units: {r['units']}, in categories: {r['units_in_categories']}, off topic: {r['off_topic_units']}, not placed: {r['unplaced_units']}"]
    if "fit" in r:
        f = r["fit"]; n = max(1, r["units_in_categories"])
        L += ["", "## Fit to the earlier codebook", "", "| result | units | share |", "|---|---|---|",
              f"| fits an existing group | {f['existing_group']} | {pct(f['existing_group'] / n)} |",
              f"| new group, existing category | {f['new_group_existing_category']} | {pct(f['new_group_existing_category'] / n)} |",
              f"| needs a new category | {f['new_category']} | {pct(f['new_category'] / n)} |",
              "", "Read the fit as an upper bound: the model was shown the old list and tends to place things that are only close."]
    L += ["", "## Categories", "", "Share of units in categories; doc share = share of on-topic documents where it appears at least once.", ""]
    if other:
        oc = {c["id"]: c["share"] for c in other["categories"]}
        L += [f"| category | share | doc share | {os.path.basename(os.path.abspath(a.compare))} |", "|---|---|---|---|"]
        L += [f"| {c['name']}{' (new)' if c['new'] else ''} | {pct(c['share'])} | {pct(c['doc_share'])} | {pct(oc[c['id']]) if c['id'] in oc else '-'} |" for c in r["categories"]]
    else:
        L += ["| category | share | doc share |", "|---|---|---|"]
        L += [f"| {c['name']}{' (new)' if c['new'] else ''} | {pct(c['share'])} | {pct(c['doc_share'])} |" for c in r["categories"]]
    if len(r["periods"]) > 1:
        L += ["", "## By period", ""]
        for p in r["periods"]:
            L += [f"### {p['period']} ({p['documents']} documents, {p['units']} units)", ""]
            L += [f"- {t['name']}: {pct(t['share'])} ({pct(t['doc_share'])} of documents)" for t in p["top"]] + [""]
    if r["reply_patterns"]:
        L += ["", "## What replies follow what posts", "", "Same document only; this does not check that the reply answers the post.", "",
              "| post | reply | share of those posts |", "|---|---|---|"]
        L += [f"| {x['post']} | {x['reply']} | {pct(x['of_post_docs'])} ({x['docs']}) |" for x in r["reply_patterns"]]
    if r["no_reply"]:
        L += ["", "## Posts left without replies", ""]
        L += [f"- {x['name']}: {pct(x['no_reply_share'])} of {x['post_docs']} posts" for x in sorted(r["no_reply"], key=lambda x: -x["no_reply_share"])]
    if r["saturation"]:
        L += ["", "## Saturation", "", "New groups per chunk while the list was being built. A falling count means new data adds little.", ""]
        L += [f"- {x['phase']} {x['from']}..{x['to']}: +{x['new_groups']} (total {x['groups']})" for x in r["saturation"]]
    if "authors" in r:
        L += ["", "## Authors", "", f"- distinct authors: {r['authors']['distinct']}; top 10% wrote {pct(r['authors']['top10pct_share_of_documents'])} of documents"]
    L += ["", "## Limits", "",
          "- Codes, groups and categories were made by a model. No person has reviewed them yet.",
          "- Counting every unit departs from classic grounded theory, which samples theoretically and does not count.",
          "- Reply patterns are co-occurrence within a document, not verified answers.",
          "- People who read but do not write are not in the data.",
          "", f"Model cost so far: {r['cost_usd']}"]
    p = os.path.join(s["_dir"], "report.md"); open(p, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"Wrote {p} and work/stats.json")

def cmd_export(a):
    s = load_study(a.dir); cb = load_codebook(a.dir)
    cb["study"] = {"question": s["question"], "context": s["context"]}
    p = os.path.join(s["_dir"], "codebook.json"); jsave(p, cb)
    print(f"Wrote {p} ({len(cb['groups'])} groups, {len(cb['categories'])} categories, no quotes)")

def cmd_demo(a):
    import shutil
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    ex = os.path.join(root, "examples")
    if not os.path.isdir(ex): sys.exit(f"examples not found at {ex}")
    os.makedirs(a.dir, exist_ok=True)
    for n in ("harbor", "lakeside"):
        d = os.path.join(a.dir, n); os.makedirs(d, exist_ok=True)
        for f in ("corpus.jsonl", "study.json"): shutil.copy(os.path.join(ex, n, f), d)
    h, l = os.path.join(a.dir, "harbor"), os.path.join(a.dir, "lakeside")
    steps = [["code", h], ["group", h], ["categorize", h], ["report", h], ["export", h],
             ["code", l], ["apply", l, "--codebook", os.path.join(h, "codebook.json")], ["report", l, "--compare", h]]
    for st in steps:
        print(f"\n== gt.py {' '.join(st)}", flush=True)
        r = subprocess.run([sys.executable, os.path.abspath(__file__)] + st)
        if r.returncode: sys.exit(r.returncode)
    print(f"\nDone. Open {os.path.join(h, 'report.md')} and {os.path.join(l, 'report.md')}")

# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ["init", "check", "code", "group", "merge", "categorize", "apply", "report", "export", "demo"]:
        p = sub.add_parser(name); p.add_argument("dir")
        if name in ("code", "group", "merge", "categorize", "apply"):
            p.add_argument("--budget", type=float, default=0, help="stop this run once it has used about this many USD (API-equivalent)")
            p.add_argument("--wait-on-limit", type=float, default=0, metavar="MIN", help="on a usage limit, wait MIN minutes and continue instead of stopping")
            p.add_argument("--workers", type=int, default=0, help="override parallel calls from study.json")
        if name == "code": p.add_argument("--limit", type=int, default=0, help="only this many batches (for a trial run)")
        if name == "merge": p.add_argument("--force", action="store_true")
        if name == "apply": p.add_argument("--codebook", required=True, help="an earlier study directory or a codebook.json")
        if name == "report": p.add_argument("--compare", help="another study directory that shares category ids (after apply)")
    a = ap.parse_args()
    ARGS.update(vars(a))
    globals()["cmd_" + a.cmd](a)

if __name__ == "__main__":
    main()
