#!/usr/bin/env python3
"""llm-wiki LLM Wiki lint. Deterministic file checks only; no LLM calls.

Usage:
  wiki_lint.py --report            full report in _schema.md §3-4 format (default)
  wiki_lint.py --quick             short summary for session start; exit 1 if CRITICAL
  wiki_lint.py --changed F [F...]  fast per-file checks for files just written
  wiki_lint.py --metrics           compute M4/M5, _sources-llm coverage and study metrics
  wiki_lint.py --json              findings, stats and ingest queue as JSON
  options: --today YYYY-MM-DD, --strict (exit 2 on CRITICAL in --changed), --no-nudge (omit the [Todo] and [Review Due] lines)
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki_config  # noqa: E402

CFG = wiki_config.load_config(ROOT)
WIKI = ROOT / CFG.get("wiki_dir", "_wiki")
HUMAN_DIRS = list(CFG.get("human_dirs", ["raw"]))
ARCHIVE_DIRS = list(CFG.get("archive_dirs", []))
CLIP_PREFIXES = [unicodedata.normalize("NFC", str(p).strip("/")) for p in CFG.get("clip_prefixes", ["raw/clippings"]) if str(p).strip("/")]
CLIP_DIRS = [p for p in CLIP_PREFIXES if "/" not in p]
LLM_DIRS = list(CFG.get("llm_dirs", ["_sources-llm"]))
WORKSPACE_DIRS = list(CFG.get("workspace_dirs", ["_workspace"]))
INBOX_DIRS = []
RAW_DIRS = list(dict.fromkeys(HUMAN_DIRS + ARCHIVE_DIRS + CLIP_DIRS))
DAILY_DIR = str(CFG.get("daily_dir", ""))
TEMPLATE_DIR = str(CFG.get("template_dir", ""))
DAILY_TEMPLATE = (ROOT / TEMPLATE_DIR / str(CFG.get("daily_template", "daily-note-template.md"))) if TEMPLATE_DIR else None
STATE_DIR = ROOT / "_tools" / ".state"
ROOT_ALLOW = set(CFG.get("root_allow", ["AGENTS.md", "CLAUDE.md", "README.md"]))
SKIP_DIRS = {".obsidian", ".trash", ".claude", ".agents", ".git", "_tools", "assets", ".opencode", ".gemini", "_archived"}
LIMITS = {"topic": 300, "moc": 200, "digest": 200, "_session-log": 500}
STALE_DAYS, MICRO_LINES, NEAR_LIMIT = 90, 100, 280
LOG_COMPACT_DAYS, QUEUE_DAYS = 30, 14
VERIFY_STALE_DAYS = 180
STUDY_STAGES = {"1", "2", "3", "mastered", "archived"}
STUDY_LEARNING = {"1", "2", "3"}
STUDY_WIP_MAX = 7
REQUIRED_HEADINGS = {
    "## Summary": "## 핵심 요약",
    "## Details": "## 상세",
    "## Sources": "## 출처",
    "## Related Topics": "## 관련 토픽",
}
LINKABLE_EXTS = (".base", ".canvas")
JUDGMENT_RE = re.compile(r"^## (?:My Judgment|내 판단)[ \t]*$(.*?)(?=^## |\Z)", re.M | re.S)
UNVERIFIED_SECTION = "## Unverified Claims"
UNVERIFIED_SECTION_RE = re.compile(r"^## (?:Unverified Claims|미확인 주장)[ \t]*$(.*?)(?=^## |\Z)", re.M | re.S)
UNVERIFIED_MARK_RE = re.compile(r"\((?:unverified|미확인)\)")
RELIABILITY_RANK = {"A": 4, "B": 3, "C": 2, "D": 1}
RELIABILITY_VALUES = set(RELIABILITY_RANK) | {"self", "secret"}
RELIABILITY_AS_SOURCE = dict(RELIABILITY_RANK, secret=RELIABILITY_RANK["D"])
CLAIM_ITEM_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\S", re.M)
LLM_SECTION = "#### Agent Session"
QUEUE_RANK = {d: i for i, d in enumerate(HUMAN_DIRS)}
MARKER_RE = re.compile(r"\b(?:q&a|qa|session|chat|conversation)\b", re.I)
LINK_RE = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")
FENCE_RE = re.compile(r"```.*?```", re.S)
CODESPAN_RE = re.compile(r"`[^`\n]*`")
URL_RE = re.compile(r"https?://\S+")
DSS_RE = re.compile(r"<!--\s*dss:auto:[^>]*:start\s*-->.*?<!--\s*dss:auto:[^>]*:end\s*-->", re.S)
LLM_SECTION_RE = re.compile(r"^#### (?:(?:Claude Code|Agent) Session|Claude Code 세션)[ \t]*$.*?(?=^#{1,4} |\Z)", re.M | re.S)
LOG_ENTRY_RE = re.compile(r"^- \*\*(\d{4}-\d{2}-\d{2})", re.M)
DATE_IN_NAME_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
CALLOUT_RE = re.compile(r"^>[ \t]*(?:Source:|출처\b)", re.M)
EMPTY_ITEM_RE = re.compile(r"(?:[-*]|\d+\.)\s*(?:\[[ xX]\])?")
WORKSPACE_EXEMPT_PREFIXES = tuple(CFG.get("workspace_exempt_prefixes", ()))
_HEAD = {}


def nfc(s):
    return unicodedata.normalize("NFC", s)


def read(p):
    return p.read_text(encoding="utf-8", errors="replace")


def strip_code(text):
    return CODESPAN_RE.sub("", FENCE_RE.sub("", text))


def links(text):
    out = []
    for m in LINK_RE.finditer(strip_code(text)):
        t = m.group(1).strip().split("/")[-1]
        if t.endswith(".md"):
            t = t[:-3]
        out.append(nfc(t))
    return out


def parse_inline_list(val):
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        return [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
    return None


def frontmatter(text):
    if text.startswith("﻿"):
        return None, text, "BOM at file start"
    if not text.startswith("---\n"):
        return None, text, "no frontmatter"
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None, text, "unterminated frontmatter"
    fm, cur = {}, None
    for line in m.group(1).splitlines():
        if re.match(r"^\s*-\s+", line) and cur:
            if not isinstance(fm.get(cur), list):
                fm[cur] = []
            fm[cur].append(re.sub(r"^\s*-\s+", "", line).strip().strip('"'))
        else:
            mm = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
            if mm:
                cur = mm.group(1)
                raw = mm.group(2).strip()
                lst = parse_inline_list(raw)
                if lst is not None:
                    fm[cur] = lst
                else:
                    val = raw.strip('"')
                    fm[cur] = [] if val == "" else val
    return fm, m.group(2), None


def kind_of(name):
    if name.startswith("topic-"):
        return "topic"
    if name.startswith("moc-"):
        return "moc"
    if name.startswith("digest-"):
        return "digest"
    return name if name.startswith("_") else "ops"


def layer_of(rel):
    rel_norm = nfc(rel).replace("\\", "/")
    parts = rel_norm.split("/")
    if len(parts) == 1:
        return "root"
    top = parts[0]
    if top == "_wiki":
        return "wiki"
    if top in LLM_DIRS:
        return "llm"
    if top in WORKSPACE_DIRS:
        return "workspace"
    if any(rel_norm == p or rel_norm.startswith(p + "/") for p in CLIP_PREFIXES):
        return "clip"
    if top in HUMAN_DIRS:
        return "human"
    if top in ARCHIVE_DIRS:
        return "archive"
    return "other"


def scan_vault():
    names = collections.defaultdict(list)
    notes = {}
    for dp, dns, fns in os.walk(ROOT):
        rel_dir = os.path.relpath(dp, ROOT)
        parts = rel_dir.split(os.sep)
        if parts[0] in SKIP_DIRS or "_archived" in parts:
            dns[:] = []
            continue
        for fn in fns:
            rel = fn if rel_dir == "." else os.path.join(rel_dir, fn)
            if fn.endswith(LINKABLE_EXTS):
                names[nfc(fn)].append(rel)
                continue
            if not fn.endswith(".md"):
                continue
            try:
                st = os.stat(os.path.join(dp, fn))
                mtime, birth = st.st_mtime, getattr(st, "st_birthtime", st.st_mtime)
            except OSError:
                mtime = birth = 0
            name = nfc(fn[:-3])
            top = nfc(rel.split(os.sep)[0]) if os.sep in rel else ""
            names[name].append(rel)
            notes[rel] = dict(rel=rel, name=name, layer=layer_of(rel), mtime=mtime, birth=birth, top=top)
    return names, notes


def pick_rel(rels):
    return sorted(rels, key=lambda r: layer_of(r) == "workspace")[0]


def note_head(rel):
    if rel not in _HEAD:
        try:
            with open(ROOT / rel, "r", encoding="utf-8", errors="replace") as f:
                head = f.read(4096)
        except OSError:
            head = ""
        fm, _, _ = frontmatter(head)
        _HEAD[rel] = (fm or {}, head)
    return _HEAD[rel]


def note_head_fm(rel):
    return note_head(rel)[0]


def written_by_llm(rel):
    return str(note_head_fm(rel).get("written-by", "")).lower() == "llm"


def source_class_of_note(rel):
    layer = layer_of(rel)
    if layer in ("llm", "workspace"):
        return "L"
    if layer == "clip":
        return "X"
    return "L" if written_by_llm(rel) else "H"


def classify_sources(fm, names, pages):
    src = fm.get("sources") if fm else None
    items = src if isinstance(src, list) else ([src] if isinstance(src, str) and src else [])
    classes, wiki_refs = [], []
    for item in items:
        item = str(item)
        targets = links(item)
        if targets:
            for t in targets:
                if t in pages:
                    classes.append("W")
                    wiki_refs.append(t)
                elif t in names:
                    classes.append(source_class_of_note(pick_rel(names[t])))
        elif "http" in item:
            classes.append("X")
        elif MARKER_RE.search(item):
            classes.append("L")
        else:
            classes.append("D")
    return classes, wiki_refs


def reachable_classes(wiki_refs, pages, seen):
    out = set()
    for t in wiki_refs:
        if t in seen or t not in pages:
            continue
        seen.add(t)
        out.update(c for c in pages[t]["classes"] if c != "W")
        out.update(reachable_classes(pages[t]["wiki_refs"], pages, seen))
    return out


def prepare_pages(pages, names):
    for p in pages.values():
        p["classes"], p["wiki_refs"] = classify_sources(p["fm"], names, pages)
    for n, p in pages.items():
        p["reach"] = reachable_classes(p["wiki_refs"], pages, {n})


def missing_required_headings(body):
    headings = {line.rstrip() for line in body.splitlines() if line.startswith("## ")}
    return [current for current, legacy in REQUIRED_HEADINGS.items()
            if current not in headings and legacy not in headings]


def template_lines():
    if not DAILY_TEMPLATE or not DAILY_TEMPLATE.exists():
        return set()
    _, body, _ = frontmatter(read(DAILY_TEMPLATE))
    return set(l.strip() for l in body.splitlines() if l.strip())


def strip_llm_zones(body):
    return LLM_SECTION_RE.sub("", DSS_RE.sub("", body))


def human_lines(text, tmpl):
    _, body, _ = frontmatter(text)
    out = []
    for line in FENCE_RE.sub("", strip_llm_zones(body)).splitlines():
        s = line.strip()
        if not s or s in tmpl or s[0] in "#><" or EMPTY_ITEM_RE.fullmatch(s):
            continue
        out.append(s)
    return out


def note_date(n):
    if DAILY_DIR and n["top"] == DAILY_DIR:
        m = DATE_IN_NAME_RE.search(n["name"])
        if m:
            try:
                return datetime.date.fromisoformat(m.group(1))
            except ValueError:
                pass
    return datetime.date.fromtimestamp(n["mtime"])


def ingest_queue(notes, referenced, today, days, tmpl):
    out = []
    for n in notes.values():
        if n["layer"] not in ("human", "clip") or (TEMPLATE_DIR and nfc(n["rel"]).startswith(TEMPLATE_DIR)):
            continue
        d = note_date(n)
        if not 0 <= (today - d).days <= days or n["name"] in referenced or written_by_llm(n["rel"]):
            continue
        hl = human_lines(read(ROOT / n["rel"]), tmpl)
        if hl:
            out.append(dict(rel=n["rel"], name=n["name"], lines=len(hl), date=d.isoformat(),
                            rank=QUEUE_RANK.get(n["top"], 9), sample=hl[0][:80], text=" ".join(hl)[:2000]))
    out.sort(key=lambda q: q["name"])
    out.sort(key=lambda q: q["date"], reverse=True)
    out.sort(key=lambda q: (q["rank"], -q["lines"]))
    return out


def log_entry_dates(text):
    out = []
    for d in LOG_ENTRY_RE.findall(text):
        try:
            out.append(datetime.date.fromisoformat(d))
        except ValueError:
            pass
    return out


def covered_months(pages):
    cov = set()
    for n, p in pages.items():
        if p["kind"] != "digest":
            continue
        m = re.match(r"digest-(\d{4}-\d{2})$", n)
        if m:
            cov.add(m.group(1))
        c = p["fm"].get("covers")
        for x in (c if isinstance(c, list) else [c] if c else []):
            if re.match(r"\d{4}-\d{2}$", str(x)):
                cov.add(str(x))
    return cov


def active_months(pages, log_dates):
    months = set(d.strftime("%Y-%m") for d in log_dates)
    for p in pages.values():
        if p["kind"] == "topic":
            d = parse_date(p["fm"].get("created"))
            if d:
                months.add(d.strftime("%Y-%m"))
    return months


def link_status(t, names, pages):
    if t in pages:
        return "wiki"
    rels = names.get(t)
    if not rels:
        return "missing"
    if all(layer_of(r) == "workspace" for r in rels):
        return "workspace"
    return "vault"


def referenced_names(pages):
    refs = set()
    for p in pages.values():
        refs.update(p["links"])
        src = p["fm"].get("sources") if p["fm"] else None
        if isinstance(src, list):
            for s in src:
                refs.update(links(s))
    return refs


def load_pages():
    pages = {}
    for p in sorted(WIKI.glob("*.md")):
        text = read(p)
        fm, body, err = frontmatter(text)
        pages[p.stem] = dict(name=p.stem, path=p, kind=kind_of(p.stem), fm=fm or {}, fm_error=err,
                             body=body, text=text, lines=text.count("\n") + (0 if text.endswith("\n") else 1),
                             body_lines=body.count("\n") + (0 if body.endswith("\n") else 1),
                             links=links(text))
    return pages


def parse_date(v):
    if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}", v):
        try:
            return datetime.date.fromisoformat(v[:10])
        except ValueError:
            return None
    return None


class Findings:
    def __init__(self):
        self.items = []

    def add(self, sev, code, page, msg):
        self.items.append(dict(sev=sev, code=code, page=page, msg=msg))

    def by(self, sev):
        return [f for f in self.items if f["sev"] == sev]

    def codes(self, sev):
        c = collections.OrderedDict()
        for f in self.by(sev):
            c.setdefault(f["code"], []).append(f)
        return c

    def count(self, code):
        return sum(1 for f in self.items if f["code"] == code)


def check_links(n, p, names, pages, F):
    is_self = p["kind"] == "topic" and str(p["fm"].get("reliability", "")) == "self"
    for l in set(p["links"]):
        st = link_status(l, names, pages)
        if st == "missing":
            F.add("CRITICAL", "broken_link", n, "[[{}]] target missing".format(l))
        elif st == "workspace" and not is_self:
            rels = [nfc(r).replace(os.sep, "/") for r in names.get(l, [])]
            if not all(any(r.startswith(pfx) for pfx in WORKSPACE_EXEMPT_PREFIXES) for r in rels):
                F.add("WARNING", "workspace_link", n, "[[{}]] exists only in _workspace".format(l))


def check_provenance(n, p, F):
    if p["kind"] != "topic" or not p["fm"] or p["fm"].get("superseded-by"):
        return
    has_judgment = any(text.strip() for text in JUDGMENT_RE.findall(p["body"]))
    stored = p["fm"].get("origin")
    if stored == "mine" and not has_judgment:
        F.add("WARNING", "origin_mismatch", n, "origin: mine is set but ## My Judgment is empty")
    p["judgment"] = has_judgment


def check_reliability(n, p, today, F):
    if p["kind"] != "topic" or not p["fm"] or p["fm"].get("superseded-by"):
        return
    rel = p["fm"].get("reliability")
    if not rel:
        F.add("WARNING", "no_reliability", n, "missing reliability (pre-audit)")
        return
    if str(rel) not in RELIABILITY_VALUES:
        F.add("WARNING", "no_reliability", n, "invalid reliability value: {}".format(rel))
        return
    if str(rel) == "secret":
        return
    vd = parse_date(p["fm"].get("verified"))
    if not vd:
        F.add("INFO", "reliability_stale", n, "reliability is set but verified date is missing")
    elif (today - vd).days > VERIFY_STALE_DAYS:
        F.add("INFO", "reliability_stale", n, "verified {} ({}d > {})".format(vd, (today - vd).days, VERIFY_STALE_DAYS))
    body = p["body"]
    sections = UNVERIFIED_SECTION_RE.findall(body)
    inline = len(UNVERIFIED_MARK_RE.findall(UNVERIFIED_SECTION_RE.sub("", body)))
    if inline:
        F.add("WARNING", "unverified_inline", n, "(unverified) {} item(s) outside `{}`".format(inline, UNVERIFIED_SECTION))
    claims = sum(len(CLAIM_ITEM_RE.findall(section)) for section in sections)
    stored = p["fm"].get("unverified", 0)
    if str(stored) != str(claims):
        F.add("WARNING", "unverified_count", n, "unverified {} != `{}` items {}".format(stored, UNVERIFIED_SECTION, claims))


def check_reliability_inheritance(n, p, pages, F):
    rel = p["fm"].get("reliability") if p["fm"] else None
    if p["kind"] != "topic" or str(rel) not in RELIABILITY_RANK:
        return
    for ref in p["wiki_refs"]:
        ref_rel = str(pages[ref]["fm"].get("reliability")) if pages[ref]["fm"] else ""
        if ref_rel in RELIABILITY_AS_SOURCE and RELIABILITY_RANK[str(rel)] > RELIABILITY_AS_SOURCE[ref_rel]:
            F.add("WARNING", "reliability_over_wiki", n, "reliability {} > cited topic [[{}]] ({})".format(rel, ref, ref_rel))


def check_study(n, p, F):
    if p["kind"] != "topic" or not p["fm"] or p["fm"].get("superseded-by"):
        return
    has_st = "study_stage" in p["fm"]
    has_nr = "next_review" in p["fm"]
    if not has_st and not has_nr:
        return
    if not has_st and has_nr:
        F.add("WARNING", "study_meta", n, "next_review set without study_stage")
        return
    st_val = p["fm"].get("study_stage")
    st = "" if isinstance(st_val, list) else str(st_val).strip()
    if st not in STUDY_STAGES:
        F.add("WARNING", "study_meta", n, "invalid study_stage value: {}".format(st or "(empty)"))
        return
    nr_val = p["fm"].get("next_review")
    if st in STUDY_LEARNING or st == "mastered":
        if not parse_date(nr_val):
            F.add("WARNING", "study_meta", n, "study_stage={} requires a valid next_review".format(st))
    elif st == "archived" and has_nr:
        F.add("INFO", "study_meta", n, "study_stage=archived still has next_review")


def pick_study_due(pages, today):
    items = []
    for n, p in pages.items():
        if p["kind"] != "topic" or not p["fm"] or p["fm"].get("superseded-by"):
            continue
        items.append({
            "topic": n,
            "stage": str(p["fm"].get("study_stage", "")).strip(),
            "next_review": p["fm"].get("next_review"),
        })
    try:
        tools_dir = str(Path(__file__).resolve().parent)
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import study_tracker as ST
        return ST.select_due_entry(items, today)
    except Exception:
        candidates = []
        for t in items:
            st = t["stage"]
            if st not in STUDY_LEARNING and st != "mastered":
                continue
            nr = parse_date(t["next_review"])
            if not nr or nr > today:
                continue
            candidates.append((0 if st in STUDY_LEARNING else 1, nr, t["topic"], st))
        if not candidates:
            return None
        _, nr, n, st = min(candidates)
        return {"topic": n, "stage": st, "next_review": str(nr), "overdue_days": (today - nr).days}


def check_time_rules(pages, today, F):
    log = pages.get("_session-log")
    dates = log_entry_dates(log["text"]) if log else []
    old = [d for d in dates if (today - d).days > LOG_COMPACT_DAYS]
    if old:
        F.add("WARNING", "log_compaction", "_session-log",
              "{} entry(s) older than {}d (oldest {})".format(len(old), LOG_COMPACT_DAYS, min(old)))
    cur = today.strftime("%Y-%m")
    gaps = sorted(m for m in active_months(pages, dates) - covered_months(pages) if m < cur)
    if gaps:
        F.add("WARNING", "digest_gap", "_wiki", "Missing Digest for month(s): " + ", ".join(gaps))
    return dict(compaction=len(old), digest_gaps=gaps)


def check_raw_layer(notes, F):
    for n in sorted(notes.values(), key=lambda x: x["name"]):
        if n["layer"] == "root" and n["rel"] not in ROOT_ALLOW:
            F.add("WARNING", "root_leak", n["name"], "note in vault root — move to raw/ or _sources-llm/")


def compute_metrics(pages, notes, referenced, today):
    live_topics = [p for p in pages.values() if p["kind"] == "topic" and not p["fm"].get("superseded-by")]
    recent_topics = [
        p for p in live_topics
        if (lambda d: d is not None and 0 <= (today - d).days <= 30)(parse_date(p["fm"].get("updated")))
    ]
    m4_ind = sum(1 for p in recent_topics if any(c in ("H", "X") for c in p["classes"]))
    m4_rel_30d = dict(sorted(collections.Counter(str(p["fm"].get("reliability", "none")) for p in recent_topics).items()))
    rel_all = dict(sorted(collections.Counter(str(p["fm"].get("reliability", "none")) for p in live_topics).items()))

    log = pages.get("_session-log")
    log_lines = log["text"].splitlines() if log else []
    recent_logs = [
        l for l in log_lines
        if l.startswith("- **") and (lambda d: d is not None and 0 <= (today - d).days <= 30)(parse_date(l[4:14]))
    ]
    m5_fixes = sum(1 for l in recent_logs if "Correction:" in l or "정정:" in l)

    llm_notes = [n for n in notes.values() if n["layer"] == "llm"]
    llm_ref = sum(1 for n in llm_notes if n["name"] in referenced)
    llm_recent = [n for n in llm_notes if 0 <= (today - note_date(n)).days <= 30]
    llm_recent_ref = sum(1 for n in llm_recent if n["name"] in referenced)

    wip = sum(1 for p in live_topics if str(p["fm"].get("study_stage", "")) in STUDY_LEARNING)
    mastered = sum(1 for p in live_topics if str(p["fm"].get("study_stage", "")) == "mastered")
    archived = sum(1 for p in live_topics if str(p["fm"].get("study_stage", "")) == "archived")
    due = sum(
        1 for p in live_topics
        if str(p["fm"].get("study_stage", "")) in (STUDY_LEARNING | {"mastered"})
        and (lambda d: d is not None and d <= today)(parse_date(p["fm"].get("next_review")))
    )
    return dict(
        m4_independent=m4_ind,
        m4_total_30d=len(recent_topics),
        m4_pct=round(100 * m4_ind / len(recent_topics)) if recent_topics else None,
        m4_rel_30d=m4_rel_30d,
        reliability_all=rel_all,
        m5_fixes=m5_fixes,
        m5_updated=len(recent_topics),
        llm_ref=llm_ref,
        llm_total=len(llm_notes),
        llm_pct=round(100 * llm_ref / len(llm_notes)) if llm_notes else None,
        llm_recent_ref=llm_recent_ref,
        llm_recent_total=len(llm_recent),
        study_wip=wip,
        study_mastered=mastered,
        study_archived=archived,
        study_due=due,
    )


def render_metrics(m, today):
    m4_pct = "{}%".format(m["m4_pct"]) if m["m4_pct"] is not None else "N/A"
    llm_pct = "{}%".format(m["llm_pct"]) if m["llm_pct"] is not None else "N/A"
    m5_pct = "{:.1f}%".format(100 * m["m5_fixes"] / m["m5_updated"]) if m["m5_updated"] else "N/A"
    lines = [
        "## Wiki Metrics — {}".format(today),
        "",
        "| Metric | Value | Notes |",
        "|---|---|---|",
        "| M4 Evidence Independence (30d) | {}/{} ({}) | Share with direct H/X sources · 30d reliability {} |".format(
            m["m4_independent"], m["m4_total_30d"], m4_pct, m["m4_rel_30d"]),
        "| M5 Correction Signal (30d) | {}/{} ({}) | `Correction:` logs ÷ 30d updated active topics |".format(
            m["m5_fixes"], m["m5_updated"], m5_pct),
        "| `_sources-llm/` Wiki Coverage | total {}/{} ({}) · 30d {}/{} | Share cited in `_wiki/` |".format(
            m["llm_ref"], m["llm_total"], llm_pct, m["llm_recent_ref"], m["llm_recent_total"]),
        "| Active Study (`study_stage`) | WIP {}/5 (max 7) · mastered {} · archived {} · due {} | Includes due reviews |".format(
            m["study_wip"], m["study_mastered"], m["study_archived"], m["study_due"]),
        "| Live Topic `reliability` | {} | Excludes stubs |".format(m["reliability_all"]),
    ]
    return "\n".join(lines)


def analyze(pages, names, notes, today, tmpl):
    F = Findings()
    topics = [n for n, p in pages.items() if p["kind"] == "topic"]
    mocs = [n for n, p in pages.items() if p["kind"] == "moc"]
    digests = [n for n, p in pages.items() if p["kind"] == "digest"]
    index_links = set(pages["_index"]["links"]) if "_index" in pages else set()
    moc_links = set()
    for m in mocs:
        moc_links.update(pages[m]["links"])

    for n, p in pages.items():
        k = p["kind"]
        if p["fm_error"]:
            F.add("CRITICAL", "frontmatter", n, p["fm_error"])
        if k == "topic" and n not in moc_links:
            F.add("CRITICAL", "orphan", n, "not linked from any MOC")
        if n != "_index" and n not in index_links:
            F.add("CRITICAL", "index_missing", n, "missing from _index.md")
        check_links(n, p, names, pages, F)
        lim = LIMITS.get(k) or LIMITS.get(n)
        if lim and p["body_lines"] > lim:
            F.add("CRITICAL", "over_limit", n, "body {} lines > {}".format(p["body_lines"], lim))
        if k == "topic":
            missing = missing_required_headings(p["body"])
            if missing:
                F.add("CRITICAL", "missing_section", n, "missing: " + ", ".join(missing))
            if p["fm"] and not p["fm"].get("sources"):
                F.add("CRITICAL", "empty_sources", n, "sources is empty")
            stub = bool(p["fm"].get("superseded-by"))
            if p["body_lines"] < MICRO_LINES and not stub:
                F.add("WARNING", "micro", n, "body {} lines < {}".format(p["body_lines"], MICRO_LINES))
            if NEAR_LIMIT <= p["body_lines"] <= LIMITS["topic"]:
                F.add("INFO", "near_limit", n, "body {} lines (near limit)".format(p["body_lines"]))
            if not stub and not CALLOUT_RE.search(p["body"]):
                F.add("WARNING", "no_callout", n, "missing `> Source:` citation in body")
            check_provenance(n, p, F)
            check_reliability(n, p, today, F)
            check_reliability_inheritance(n, p, pages, F)
            check_study(n, p, F)
        if p["fm"]:
            for key in ("created", "updated"):
                if key not in p["fm"] and k in ("topic", "moc", "digest"):
                    F.add("WARNING", "fm_field", n, "missing {}".format(key))
            if not p["fm"].get("tags", []) and k in ("topic", "moc", "digest"):
                F.add("WARNING", "fm_field", n, "missing tags")
            if "type" not in p["fm"]:
                F.add("WARNING", "fm_field", n, "missing type (§6)")
            if str(p["fm"].get("contested", "")).lower() == "true":
                F.add("INFO", "contested", n, "conflicting claims listed side-by-side")
            sb = p["fm"].get("superseded-by")
            if sb:
                for l in (links(str(sb)) or [str(sb).strip().strip("[]")]):
                    if l not in pages and l not in names:
                        F.add("CRITICAL", "broken_link", n, "superseded-by [[{}]] target missing".format(l))
                F.add("INFO", "superseded", n, "-> {}".format(sb))
            d = parse_date(p["fm"].get("updated"))
            if d and (today - d).days > STALE_DAYS and k in ("topic", "moc"):
                F.add("WARNING", "stale", n, "updated {} ({}d)".format(d, (today - d).days))

    one_way = 0
    for a in topics:
        for b in set(pages[a]["links"]):
            if b.startswith("topic-") and b in pages and b != a and a not in set(pages[b]["links"]):
                one_way += 1
                F.add("INFO", "one_way", a, "-> {} missing backlink".format(b))

    for n, p in pages.items():
        for l in set(links("\n".join(m.group(0) for m in LINK_RE.finditer(strip_code(p["text"])) if "/" not in m.group(1)))):
            rels = [r for r in names.get(l, []) if layer_of(r) != "workspace"]
            if len(rels) > 1:
                F.add("INFO", "ambiguous", n, "[[{}]] matches {} notes".format(l, len(rels)))

    if not digests:
        F.add("CRITICAL", "no_digest", "_wiki", "no Digest found")
    todo = check_time_rules(pages, today, F)
    referenced = referenced_names(pages)
    check_raw_layer(notes, F)
    queue = ingest_queue(notes, referenced, today, QUEUE_DAYS, tmpl)

    coverage = {}
    for d in RAW_DIRS:
        tot = ref = 0
        for n in notes.values():
            if n["top"] == d:
                tot += 1
                ref += n["name"] in referenced
        coverage[d] = (ref, tot)
    metrics = compute_metrics(pages, notes, referenced, today)
    updated = [parse_date(p["fm"].get("updated")) for p in pages.values() if p["fm"]]
    updated = [d for d in updated if d]
    tl = [pages[t]["body_lines"] for t in topics] or [0]
    live = [t for t in topics if not pages[t]["fm"].get("superseded-by")]
    study_wip = sum(1 for t in live if str(pages[t]["fm"].get("study_stage", "")) in STUDY_LEARNING)
    study_mastered = sum(1 for t in live if str(pages[t]["fm"].get("study_stage", "")) == "mastered")
    if study_wip > STUDY_WIP_MAX:
        F.add("WARNING", "study_wip_over", "_wiki", "active study WIP {} > {}".format(study_wip, STUDY_WIP_MAX))
    study_due = pick_study_due(pages, today)
    todo.update(queue=len(queue), root_leak=F.count("root_leak"))
    stats = dict(pages=len(pages), topics=len(topics), mocs=len(mocs), digests=len(digests),
                 latest_digest=max(digests) if digests else None, last_update=max(updated) if updated else None,
                 topic_avg=round(sum(tl) / len(tl)), topic_median=sorted(tl)[len(tl) // 2],
                 one_way=one_way, coverage=coverage,
                 llm_coverage=(metrics["llm_ref"], metrics["llm_total"]),
                 metrics=metrics,
                 reliability=metrics["reliability_all"],
                 judgment="{}/{}".format(sum(1 for t in live if pages[t].get("judgment")), len(live)),
                 study_wip=study_wip, study_mastered=study_mastered, study_due=study_due,
                 todo=todo, queue=queue)
    return F, stats


def recent_log(n=3):
    p = WIKI / "_session-log.md"
    if not p.exists():
        return []
    out = []
    for line in read(p).splitlines():
        if line.startswith("- **"):
            out.append(line[:110] + ("…" if len(line) > 110 else ""))
            if len(out) >= n:
                break
    return out


def todo_line(todo):
    parts = []
    if todo.get("compaction"):
        parts.append("log compaction {} item(s)".format(todo["compaction"]))
    if todo.get("digest_gaps"):
        parts.append("missing Digest " + ", ".join(todo["digest_gaps"]))
    if todo.get("queue"):
        parts.append("ingest queue {} item(s)".format(todo["queue"]))
    if todo.get("root_leak"):
        parts.append("root leak {} note(s)".format(todo["root_leak"]))
    return "[Todo] " + " · ".join(parts) if parts else ""


def pages_of(items):
    return list(dict.fromkeys(f["page"] for f in items))


GROUPED_WARN = ("stale", "no_callout", "micro", "fm_field", "root_leak",
                "workspace_link", "origin_mismatch",
                "no_reliability", "unverified_inline", "unverified_count", "reliability_over_wiki",
                "study_meta")
GROUPED_INFO = ("one_way", "ambiguous", "reliability_stale")


def render_report(F, stats, today):
    L = ["## Wiki Lint Report — {}".format(today), ""]
    for sev, title in (("CRITICAL", "CRITICAL (Action Required)"), ("WARNING", "WARNING (Recommended)")):
        L += ["### {}".format(title)]
        codes = F.codes(sev)
        if not codes:
            L.append("- None")
        for code, items in codes.items():
            if code in GROUPED_WARN:
                L.append("- [ ] {} ({}): ".format(code, len(items)) + ", ".join(pages_of(items)[:8]) + (" ..." if len(pages_of(items)) > 8 else ""))
            else:
                for f in items:
                    L.append("- [ ] {} `{}` — {}".format(code, f["page"], f["msg"]))
        L.append("")
    L += ["### INFO (Reference)"]
    for code, items in F.codes("INFO").items():
        if code in GROUPED_INFO:
            L.append("- {} ({})".format(code, len(items)))
        else:
            for f in items:
                L.append("- {} `{}` — {}".format(code, f["page"], f["msg"]))
    m = stats["metrics"]
    m4_pct = "{}%".format(m["m4_pct"]) if m["m4_pct"] is not None else "N/A"
    llm_pct = "{}%".format(m["llm_pct"]) if m["llm_pct"] is not None else "N/A"
    L += ["", "### Statistics",
          "- Total wiki pages: {} (Topic {}, MOC {}, Digest {})".format(stats["pages"], stats["topics"], stats["mocs"], stats["digests"]),
          "- Topic body length: avg {} lines, median {} lines (excluding frontmatter)".format(stats["topic_avg"], stats["topic_median"]),
          "- Last updated: {} · Latest Digest: {}".format(stats["last_update"], stats["latest_digest"]),
          "- One-way topic links: {} · reliability distribution: {}".format(stats["one_way"], stats["reliability"]),
          "- `_sources-llm/` coverage: {}/{} ({}) · M4(30d H/X): {}/{} ({}) · M5(30d corrections): {}/{}".format(
              m["llm_ref"], m["llm_total"], llm_pct, m["m4_independent"], m["m4_total_30d"], m4_pct, m["m5_fixes"], m["m5_updated"]),
          "- Active study: WIP {}/5 (max 7) · mastered {} · My Judgment: {}".format(
              stats["study_wip"], stats["study_mastered"], stats["judgment"])]
    due = stats.get("study_due")
    if due:
        L.append("- [Review Due] [[{}]] ({}, due {})".format(
            due["topic"], "mastered" if due["stage"] == "mastered" else "Stage " + due["stage"], due["next_review"]))
    t = todo_line(stats["todo"])
    if t:
        L.append("- " + t)
    return "\n".join(L)


def render_quick(F, stats, nudge=True):
    crit = F.codes("CRITICAL")
    warn = F.codes("WARNING")
    L = ["[wiki] {}p (topic {}, moc {}, digest {}) · latest digest {} · last updated {}".format(
        stats["pages"], stats["topics"], stats["mocs"], stats["digests"], stats["latest_digest"] or "none", stats["last_update"])]
    if crit:
        L.append("[CRITICAL] " + "; ".join("{} {} ({}{})".format(c, len(v), ", ".join(x["page"] for x in v[:3]), "..." if len(v) > 3 else "") for c, v in crit.items()))
    else:
        L.append("[CRITICAL] None")
    L.append("[WARNING] " + ", ".join("{} {}".format(c, len(v)) for c, v in warn.items()) if warn else "[WARNING] None")
    log = recent_log(3)
    if log:
        L.append("[Recent Session Log]")
        L += ["  " + x for x in log]
    due = stats.get("study_due") if nudge else None
    if due:
        if due["stage"] in STUDY_LEARNING:
            L.append("[Review Due] [[{}]] (Stage {}, due {}) — type 'review' for 1-minute 1-question check".format(
                due["topic"], due["stage"], due["next_review"]))
        else:
            L.append("[Review Due] [[{}]] (mastered, due {}) — type 'review' for 1-minute 1-question check".format(
                due["topic"], due["next_review"]))
    t = todo_line(stats["todo"]) if nudge else ""
    if t:
        L.append(t)
    L.append("[Next] Read _schema -> _index -> _session-log before editing. Full check: python3 -I -B _tools/wiki_lint.py --report")
    return "\n".join(L)


def check_changed(paths, pages, names, today):
    F = Findings()
    index_links = set(pages["_index"]["links"]) if "_index" in pages else set()
    moc_links = set()
    for m, p in pages.items():
        if p["kind"] == "moc":
            moc_links.update(p["links"])
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        try:
            rel = p.resolve().relative_to(WIKI)
        except ValueError:
            continue
        if p.suffix != ".md" or len(rel.parts) != 1:
            continue
        n = p.stem
        if n not in pages:
            F.add("CRITICAL", "missing_file", n, "file not found (deleted?)")
            continue
        pg = pages[n]
        k = pg["kind"]
        if pg["fm_error"]:
            F.add("CRITICAL", "frontmatter", n, pg["fm_error"])
        if k == "topic":
            missing = missing_required_headings(pg["body"])
            if missing:
                F.add("CRITICAL", "missing_section", n, "missing: " + ", ".join(missing))
            if pg["fm"] and not pg["fm"].get("sources"):
                F.add("CRITICAL", "empty_sources", n, "sources is empty — link raw notes or URLs")
            stub = bool(pg["fm"].get("superseded-by")) if pg["fm"] else False
            if pg["body_lines"] < MICRO_LINES and not stub:
                F.add("WARNING", "micro", n, "body {} lines < {} (consider merging into parent topic)".format(pg["body_lines"], MICRO_LINES))
            if not stub and not CALLOUT_RE.search(pg["body"]):
                F.add("WARNING", "no_callout", n, "missing `> Source:` citation in body")
            for b in set(pg["links"]):
                if b.startswith("topic-") and b in pages and b != n and n not in set(pages[b]["links"]):
                    F.add("INFO", "one_way", n, "[[{}]] missing backlink".format(b))
            check_provenance(n, pg, F)
            check_reliability(n, pg, today, F)
            check_reliability_inheritance(n, pg, pages, F)
            check_study(n, pg, F)
        lim = LIMITS.get(k) or LIMITS.get(n)
        if lim and pg["body_lines"] > lim:
            F.add("CRITICAL", "over_limit", n, "body {} lines > {}".format(pg["body_lines"], lim))
        check_links(n, pg, names, pages, F)
        if k in ("topic", "moc", "digest"):
            if n not in index_links:
                F.add("PENDING", "index_sync", n, "missing from _index.md — add in this turn")
            if k == "topic" and n not in moc_links:
                F.add("PENDING", "moc_sync", n, "missing from MOC — add to relevant moc-*")
        if pg["fm"]:
            if "type" not in pg["fm"]:
                F.add("WARNING", "fm_field", n, "missing type (§6)")
            if k in ("topic", "moc", "digest"):
                d = parse_date(pg["fm"].get("updated"))
                if d and d != today:
                    F.add("INFO", "updated_date", n, "updated={} (today is {})".format(d, today))
    return F


def run(today):
    names, notes = scan_vault()
    pages = load_pages()
    prepare_pages(pages, names)
    tmpl = template_lines()
    F, stats = analyze(pages, names, notes, today, tmpl)
    return F, stats, pages, names, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--report", action="store_true")
    g.add_argument("--quick", action="store_true")
    g.add_argument("--changed", nargs="+", metavar="FILE")
    g.add_argument("--metrics", action="store_true")
    g.add_argument("--json", action="store_true")
    ap.add_argument("--today", default=None)
    ap.add_argument("--strict", action="store_true", help="--changed: exit 2 on CRITICAL")
    ap.add_argument("--no-nudge", action="store_true", help="--quick: omit the [Todo] and [Review Due] lines")
    a = ap.parse_args()
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    if a.changed is not None:
        names, notes = scan_vault()
        pages = load_pages()
        prepare_pages(pages, names)
        F = check_changed(a.changed, pages, names, today)
        if not F.items:
            print("[wiki-lint] OK")
            return 0
        order = {"CRITICAL": 0, "PENDING": 1, "WARNING": 2, "INFO": 3}
        for f in sorted(F.items, key=lambda f: order[f["sev"]]):
            print("[{}] {}: {}".format(f["sev"], f["page"], f["msg"]))
        return 2 if (a.strict and F.by("CRITICAL")) else 0
    F, stats, pages, names, notes = run(today)
    if a.json:
        print(json.dumps(dict(findings=F.items, stats=stats), ensure_ascii=False, indent=1, default=str))
        return 0
    if a.metrics:
        print(render_metrics(stats["metrics"], today))
        return 0
    if a.quick:
        print(render_quick(F, stats, nudge=not a.no_nudge))
        return 1 if F.by("CRITICAL") else 0
    print(render_report(F, stats, today))
    return 0


if __name__ == "__main__":
    sys.exit(main())
