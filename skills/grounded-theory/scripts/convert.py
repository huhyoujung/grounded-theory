#!/usr/bin/env python3
"""Turn common exports into corpus.jsonl for gt.py.

csv      one row per item. Reviews, survey answers, tickets: each row becomes a document.
         With --thread, rows sharing a thread id become one document: the earliest row is the
         post, the rest are replies.
           convert.py csv reviews.csv --text content --date at --id reviewId [--author userName] [--title title]
           convert.py csv comments.csv --text body --date created --thread post_id --author user
transcript  text files with "Speaker: what they said" lines. Each file becomes one document and
         each turn a reply, so every answer is coded.
           convert.py transcript interviews/*.txt --date 2026-05-01 [--interviewer Interviewer]

Writes to stdout; redirect to corpus.jsonl. Remove personal data before or after converting.
"""
import argparse, collections, csv, json, os, re, sys

def out(doc): sys.stdout.write(json.dumps(doc, ensure_ascii=False) + "\n")

def cmd_csv(a):
    rows = list(csv.DictReader(open(a.file, encoding=a.encoding, newline="")))
    if not rows: sys.exit("empty file")
    for col in [a.text, a.date] + [c for c in (a.id, a.author, a.title, a.thread) if c]:
        if col not in rows[0]: sys.exit(f"column '{col}' not found. Columns: {', '.join(rows[0])}")
    get = lambda r, c: (r.get(c) or "").strip() if c else ""
    if not a.thread:
        n = 0
        for i, r in enumerate(rows, 1):
            if not get(r, a.text): continue
            d = {"id": get(r, a.id) or str(i), "date": get(r, a.date)[:10], "body": get(r, a.text), "replies": []}
            if a.author: d["author"] = get(r, a.author)
            if a.title and get(r, a.title): d["title"] = get(r, a.title)
            out(d); n += 1
        return print(f"{n} documents", file=sys.stderr)
    th = collections.OrderedDict()
    for r in rows:
        if get(r, a.text): th.setdefault(get(r, a.thread), []).append(r)
    for tid, rs in th.items():
        rs.sort(key=lambda r: get(r, a.date)); p = rs[0]; op = get(p, a.author)
        d = {"id": tid, "date": get(p, a.date)[:10], "body": get(p, a.text),
             "replies": [{"author": get(r, a.author) or None, "body": get(r, a.text), "op": bool(op) and get(r, a.author) == op, "depth": 0} for r in rs[1:]]}
        if op: d["author"] = op
        if a.title and get(p, a.title): d["title"] = get(p, a.title)
        out(d)
    print(f"{len(th)} documents from {len(rows)} rows", file=sys.stderr)

def cmd_transcript(a):
    turn = re.compile(r"^\s*([^:\n]{1,40}):\s*(.+)$")
    for f in a.files:
        turns, cur = [], None
        for line in open(f, encoding=a.encoding):
            m = turn.match(line)
            if m: cur = [m.group(1).strip(), m.group(2).strip()]; turns.append(cur)
            elif cur and line.strip(): cur[1] += " " + line.strip()
        if not turns: print(f"skipped {f}: no 'Speaker: text' lines", file=sys.stderr); continue
        name = os.path.splitext(os.path.basename(f))[0]
        out({"id": name, "date": a.date, "author": a.interviewer, "title": f"Interview {name}",
             "body": f"Interview {name}. Questions are by {a.interviewer}.",
             "replies": [{"author": s, "body": t, "op": s == a.interviewer, "depth": 0} for s, t in turns]})
    print(f"{len(a.files)} files", file=sys.stderr)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(dest="cmd", required=True)
c = sub.add_parser("csv"); c.add_argument("file"); c.add_argument("--text", required=True); c.add_argument("--date", required=True)
for o in ("--id", "--author", "--title", "--thread"): c.add_argument(o)
c.add_argument("--encoding", default="utf-8-sig")
t = sub.add_parser("transcript"); t.add_argument("files", nargs="+"); t.add_argument("--date", required=True)
t.add_argument("--interviewer", default="Interviewer"); t.add_argument("--encoding", default="utf-8")
a = ap.parse_args(); {"csv": cmd_csv, "transcript": cmd_transcript}[a.cmd](a)
