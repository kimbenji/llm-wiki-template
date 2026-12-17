#!/usr/bin/env python3
"""Spaced-repetition / internalization study tracker for llm-wiki _wiki topics.

Uses Python 3.9+ standard library only (-I -B safe).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]
STUDY_LEARNING = {"1", "2", "3"}
STUDY_STAGES = STUDY_LEARNING | {"mastered", "archived"}
DEFAULT_WIP_LIMIT = 5
DEFAULT_MAX_WIP = 7

FM_KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(.*)$")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def parse_date(val: Any) -> Optional[datetime.date]:
    if isinstance(val, str) and re.match(r"^\d{4}-\d{2}-\d{2}", val.strip()):
        try:
            return datetime.date.fromisoformat(val.strip()[:10])
        except ValueError:
            return None
    return None


def parse_frontmatter(text: str) -> Tuple[Optional[Dict[str, Any]], str, Optional[str]]:
    if text.startswith("\ufeff"):
        return None, text, "BOM at file start"
    if not text.startswith("---\n"):
        return None, text, "no frontmatter"
    if text == "---\n---" or text.startswith("---\n---\n"):
        tail = text[8:] if text.startswith("---\n---\n") else ""
        return {}, tail, None
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None, text, "unterminated frontmatter"
    fm: Dict[str, Any] = {}
    cur: Optional[str] = None
    for line in m.group(1).splitlines():
        if re.match(r"^\s*-\s+", line) and cur:
            if not isinstance(fm.get(cur), list):
                fm[cur] = []
            fm[cur].append(nfc(re.sub(r"^\s*-\s+", "", line).strip().strip('"').strip("'")))
        else:
            mm = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
            if mm:
                cur = nfc(mm.group(1))
                raw = mm.group(2).strip()
                if raw.startswith("[") and raw.endswith("]"):
                    inner = raw[1:-1].strip()
                    fm[cur] = [nfc(x.strip().strip('"').strip("'")) for x in inner.split(",") if x.strip()]
                else:
                    val = raw.strip('"').strip("'")
                    fm[cur] = [] if val == "" else nfc(val)
    return fm, m.group(2), None


def edit_frontmatter_text(text: str, updates: Dict[str, str], deletes: Set[str]) -> str:
    if text.startswith("\ufeff"):
        raise ValueError("BOM at file start")
    if not text.startswith("---\n"):
        raise ValueError("no frontmatter")

    if text == "---\n---" or text.startswith("---\n---\n"):
        fm_lines: List[str] = []
        tail = text[4:]
    else:
        m = re.match(r"^---\n(.*?)\n(---(?:\n.*|\Z))", text, re.S)
        if not m:
            raise ValueError("unterminated frontmatter")
        fm_lines = m.group(1).splitlines()
        tail = m.group(2)

    new_lines: List[str] = []
    seen: Set[str] = set()
    skip_cont = False
    for line in fm_lines:
        if skip_cont:
            if line.startswith((" ", "\t")):
                continue
            skip_cont = False
        km = FM_KEY_RE.match(line)
        if km:
            key = nfc(km.group(1))
            if key in deletes:
                skip_cont = True
                continue
            if key in updates:
                new_lines.append("{}: {}".format(key, updates[key]))
                seen.add(key)
                skip_cont = True
                continue
        new_lines.append(nfc(line))

    for key, formatted in updates.items():
        if key not in seen and key not in deletes:
            new_lines.append("{}: {}".format(key, formatted))

    if new_lines:
        return "---\n" + "\n".join(new_lines) + "\n" + tail
    return "---\n" + tail


def resolve_root(root: Optional[Path] = None) -> Path:
    return Path(root).resolve() if root is not None else ROOT


def resolve_state_path(root: Optional[Path] = None, state_path: Optional[Path] = None) -> Path:
    if state_path is not None:
        return Path(state_path)
    env_state = os.environ.get("WIKI_STUDY_STATE")
    if env_state:
        return Path(env_state)
    return resolve_root(root) / "_tools" / ".study_state.json"


def load_state(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {"hits": {}}
    raw = path.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return {"hits": {}}
    data = json.loads(raw)
    if not isinstance(data, dict):
        return {"hits": {}}
    hits = data.get("hits")
    if not isinstance(hits, dict):
        data["hits"] = {}
    return data


def save_state(path: Path, state: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def normalize_topic_name(topic_arg: str) -> str:
    s = nfc(topic_arg.strip())
    if s.endswith(".md") or "/" in s or "\\" in s:
        s = Path(s).stem
    return nfc(s)


def resolve_topic(topic_arg: str, root: Optional[Path] = None) -> Tuple[str, Path, Dict[str, Any], str]:
    r = resolve_root(root)
    wiki = r / "_wiki"
    name = normalize_topic_name(topic_arg)
    candidate = wiki / (name + ".md")
    path: Optional[Path] = candidate if candidate.is_file() else None
    if path is None and wiki.is_dir():
        for p in sorted(wiki.glob("*.md")):
            if nfc(p.stem) == name:
                path = p
                break
    if path is None:
        raise FileNotFoundError("Topic file not found: _wiki/{}.md".format(name))
    text = path.read_text(encoding="utf-8", errors="replace")
    fm, _, err = parse_frontmatter(text)
    if err or fm is None:
        raise ValueError("Frontmatter error ({}): {}".format(name, err))
    if not name.startswith("topic-") and fm.get("type") != "topic":
        raise ValueError("Not a topic note: {}".format(name))
    if fm.get("superseded-by"):
        raise ValueError("Superseded stub topic cannot be modified: {} -> {}".format(name, fm.get("superseded-by")))
    return name, path, fm, text


def extract_stage(fm: Dict[str, Any]) -> Optional[str]:
    val = fm.get("study_stage")
    if val in (None, "", []):
        return None
    return str(val).strip()


def scan_topics(root: Optional[Path] = None) -> List[Dict[str, Any]]:
    r = resolve_root(root)
    wiki = r / "_wiki"
    if not wiki.is_dir():
        return []
    out: List[Dict[str, Any]] = []
    for p in sorted(wiki.glob("*.md")):
        name = nfc(p.stem)
        if not name.startswith("topic-"):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        fm, _, err = parse_frontmatter(text)
        if err or not fm or fm.get("superseded-by"):
            continue
        stage = extract_stage(fm)
        nr = parse_date(fm.get("next_review"))
        out.append({"topic": name, "path": p, "stage": stage, "next_review": nr})
    return out


def format_stage_yaml(stage: str) -> str:
    if stage in STUDY_LEARNING:
        return stage
    return '"{}"'.format(stage)


def format_date_yaml(d: datetime.date) -> str:
    return '"{}"'.format(d.isoformat())


def write_study_fields(
    path: Path,
    text: str,
    updates: Dict[str, str],
    deletes: Set[str],
    today: Optional[datetime.date] = None,
) -> None:
    merged = dict(updates)
    if today is not None and "updated" not in deletes:
        merged.setdefault("updated", format_date_yaml(today))
    updated = edit_frontmatter_text(text, merged, deletes)
    path.write_text(updated, encoding="utf-8")


def record_hit(
    topic_arg: str,
    today: datetime.date,
    root: Optional[Path] = None,
    state_path: Optional[Path] = None,
) -> Dict[str, Any]:
    name, _, fm, _ = resolve_topic(topic_arg, root)
    sp = resolve_state_path(root, state_path)
    state = load_state(sp)
    hits = state.setdefault("hits", {})
    prev = hits.get(name) if isinstance(hits.get(name), dict) else {}
    query_count = int(prev.get("query_count", prev.get("count", 0))) + 1
    today_str = today.isoformat()
    hits[name] = {"query_count": query_count, "last": today_str}
    save_state(sp, state)
    stage = extract_stage(fm)
    return {
        "topic": name,
        "query_count": query_count,
        "last": today_str,
        "study_stage": stage,
        "suggest_enqueue": bool(query_count >= 2 and stage is None),
    }


def _due_entry(item: Dict[str, Any], today: datetime.date) -> Dict[str, Any]:
    nr: datetime.date = item["next_review"]
    return {
        "topic": item["topic"],
        "stage": item["stage"],
        "next_review": nr.isoformat(),
        "overdue_days": (today - nr).days,
    }


def collect_status(today: datetime.date, root: Optional[Path] = None) -> Dict[str, Any]:
    topics = scan_topics(root)
    wip_raw = [t for t in topics if t["stage"] in STUDY_LEARNING]
    mastered_raw = [t for t in topics if t["stage"] == "mastered"]
    archived_raw = [t for t in topics if t["stage"] == "archived"]

    wip_raw.sort(key=lambda t: (int(t["stage"]), t["next_review"] or datetime.date.max, t["topic"]))
    mastered_raw.sort(key=lambda t: (t["next_review"] or datetime.date.max, t["topic"]))

    due_raw = [
        t for t in (wip_raw + mastered_raw)
        if t["next_review"] is not None and t["next_review"] <= today
    ]
    due_raw.sort(key=lambda t: (0 if t["stage"] in STUDY_LEARNING else 1, t["next_review"], t["topic"]))

    def fmt_item(t: Dict[str, Any]) -> Dict[str, Any]:
        nr = t["next_review"]
        return {
            "topic": t["topic"],
            "stage": t["stage"],
            "next_review": nr.isoformat() if nr else None,
            "due": bool(nr is not None and nr <= today),
            "overdue_days": (today - nr).days if nr else None,
        }

    return {
        "today": today.isoformat(),
        "wip": [fmt_item(t) for t in wip_raw],
        "wip_count": len(wip_raw),
        "mastered": [fmt_item(t) for t in mastered_raw],
        "mastered_count": len(mastered_raw),
        "archived_count": len(archived_raw),
        "due": [_due_entry(t, today) for t in due_raw],
        "due_count": len(due_raw),
    }


def select_due_entry(items: List[Dict[str, Any]], today: datetime.date) -> Optional[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    for t in items:
        st = t.get("stage")
        if st not in STUDY_LEARNING and st != "mastered":
            continue
        nr_raw = t.get("next_review")
        nr = nr_raw if isinstance(nr_raw, datetime.date) else parse_date(nr_raw)
        if nr is None or nr > today:
            continue
        candidates.append({"topic": t["topic"], "stage": st, "next_review": nr})
    if not candidates:
        return None
    candidates.sort(key=lambda t: (0 if t["stage"] in STUDY_LEARNING else 1, t["next_review"], t["topic"]))
    return _due_entry(candidates[0], today)


def pick_due(today: datetime.date, root: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    return select_due_entry(scan_topics(root), today)


def enqueue_topic(
    topic_arg: str,
    today: datetime.date,
    wip_limit: int = DEFAULT_WIP_LIMIT,
    max_wip: int = DEFAULT_MAX_WIP,
    root: Optional[Path] = None,
) -> Tuple[int, List[str]]:
    name, path, fm, text = resolve_topic(topic_arg, root)
    stage = extract_stage(fm)
    if stage in STUDY_LEARNING:
        nr = fm.get("next_review") or "unset"
        return 0, ["Already in active study: [[{}]] (Stage {}, next_review {})".format(name, stage, nr)]

    topics = scan_topics(root)
    wip = [t for t in topics if t["stage"] in STUDY_LEARNING]
    wip.sort(key=lambda t: (int(t["stage"]), t["next_review"] or datetime.date.max, t["topic"]))

    if len(wip) >= max_wip:
        lines = ["[BLOCKED] WIP limit reached ({}/{}): cannot enqueue [[{}]]".format(len(wip), max_wip, name), "Current WIP topics:"]
        for t in wip:
            nr = t["next_review"].isoformat() if t["next_review"] else "unset"
            lines.append("- [[{}]] (Stage {}, next_review {})".format(t["topic"], t["stage"], nr))
        return 1, lines

    msgs: List[str] = []
    if len(wip) >= wip_limit:
        msgs.append("[WARN] WIP recommended limit reached ({}/{} — max {} allowed)".format(len(wip), wip_limit, max_wip))

    next_rev = today + datetime.timedelta(days=1)
    write_study_fields(
        path,
        text,
        {"study_stage": format_stage_yaml("1"), "next_review": format_date_yaml(next_rev)},
        set(),
        today=today,
    )
    msgs.append("Enqueued: [[{}]] (Stage 1, next_review {})".format(name, next_rev.isoformat()))
    return 0, msgs


def _has_judgment_content(text: str) -> bool:
    sections = re.findall(r"^## (?:My Judgment|내 판단)[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return any(section.strip() for section in sections)


def pass_topic(
    topic_arg: str,
    today: datetime.date,
    root: Optional[Path] = None,
) -> Tuple[int, List[str]]:
    name, path, fm, text = resolve_topic(topic_arg, root)
    stage = extract_stage(fm)
    transitions = {
        "1": ("2", 7),
        "2": ("3", 21),
        "3": ("mastered", 90),
        "mastered": ("mastered", 180),
    }
    if stage not in transitions:
        return 1, ["[ERROR] Cannot pass from current state: [[{}]] (study_stage={})".format(name, stage or "none")]
    next_stage, days = transitions[stage]
    next_rev = today + datetime.timedelta(days=days)
    write_study_fields(
        path,
        text,
        {"study_stage": format_stage_yaml(next_stage), "next_review": format_date_yaml(next_rev)},
        set(),
        today=today,
    )
    msgs: List[str] = []
    if stage == "3" and not _has_judgment_content(text):
        msgs.append("[WARN] [[{}]] has an empty `## My Judgment` section. Record user judgment and check `origin: mine` if used.".format(name))
    label = "mastered" if next_stage == "mastered" else "Stage {}".format(next_stage)
    msgs.append("Passed: [[{}]] {} -> {}, next_review {} (+{}d)".format(name, stage, label, next_rev.isoformat(), days))
    return 0, msgs


def fail_topic(
    topic_arg: str,
    today: datetime.date,
    max_wip: int = DEFAULT_MAX_WIP,
    root: Optional[Path] = None,
) -> Tuple[int, List[str]]:
    name, path, fm, text = resolve_topic(topic_arg, root)
    stage = extract_stage(fm)
    if stage in STUDY_LEARNING:
        next_rev = today + datetime.timedelta(days=1)
        write_study_fields(
            path,
            text,
            {"study_stage": format_stage_yaml("1"), "next_review": format_date_yaml(next_rev)},
            set(),
            today=today,
        )
        return 0, ["Reset: [[{}]] (Stage {} -> Stage 1, next_review {})".format(name, stage, next_rev.isoformat())]

    if stage == "mastered":
        wip_count = sum(1 for t in scan_topics(root) if t["stage"] in STUDY_LEARNING)
        if wip_count < max_wip:
            next_rev = today + datetime.timedelta(days=1)
            write_study_fields(
                path,
                text,
                {"study_stage": format_stage_yaml("1"), "next_review": format_date_yaml(next_rev)},
                set(),
                today=today,
            )
            return 0, ["Reset: [[{}]] (mastered -> Stage 1, next_review {})".format(name, next_rev.isoformat())]
        next_rev = today + datetime.timedelta(days=7)
        write_study_fields(
            path,
            text,
            {"study_stage": format_stage_yaml("mastered"), "next_review": format_date_yaml(next_rev)},
            set(),
            today=today,
        )
        return 0, [
            "[WARN] WIP limit ({}/{}) prevents return to Stage 1 — kept mastered, next_review {} (+7d)".format(
                wip_count, max_wip, next_rev.isoformat()
            )
        ]

    return 1, ["[ERROR] Cannot fail from current state: [[{}]] (study_stage={})".format(name, stage or "none")]


def drop_topic(topic_arg: str, root: Optional[Path] = None, today: Optional[datetime.date] = None) -> Tuple[int, List[str]]:
    name, path, _, text = resolve_topic(topic_arg, root)
    write_study_fields(path, text, {}, {"study_stage", "next_review"}, today=today or datetime.date.today())
    return 0, ["Dropped from active study (returned to reference): [[{}]]".format(name)]


def archive_topic(topic_arg: str, root: Optional[Path] = None, today: Optional[datetime.date] = None) -> Tuple[int, List[str]]:
    name, path, _, text = resolve_topic(topic_arg, root)
    write_study_fields(
        path,
        text,
        {"study_stage": format_stage_yaml("archived")},
        {"next_review"},
        today=today or datetime.date.today(),
    )
    return 0, ["Archived: [[{}]] (study_stage: archived)".format(name)]


def render_status_text(st: Dict[str, Any]) -> str:
    lines = [
        "=== Active Study Status ({}) ===".format(st["today"]),
        "WIP (Stage 1-3): {}".format(st["wip_count"]),
    ]
    for item in st["wip"]:
        due_tag = " [DUE {}d overdue]".format(item["overdue_days"]) if item["due"] else ""
        lines.append("  - [[{}]] Stage {} · next_review {}{}".format(
            item["topic"], item["stage"], item["next_review"] or "unset", due_tag))
    lines.append("Mastered: {}".format(st["mastered_count"]))
    for item in st["mastered"]:
        due_tag = " [DUE {}d overdue]".format(item["overdue_days"]) if item["due"] else ""
        lines.append("  - [[{}]] next_review {}{}".format(
            item["topic"], item["next_review"] or "unset", due_tag))
    lines.append("Archived: {}".format(st["archived_count"]))
    lines.append("Due: {}".format(st["due_count"]))
    for item in st["due"]:
        lines.append("  - [[{}]] (stage {}, due {}, {}d overdue)".format(
            item["topic"], item["stage"], item["next_review"], item["overdue_days"]))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS, help="vault root override")
    common.add_argument("--state", default=argparse.SUPPRESS, help="state json file override")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=None, help="vault root override")
    ap.add_argument("--state", default=None, help="state json file override")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_hit = sub.add_parser("hit", parents=[common], help="Record +1 query hit")
    p_hit.add_argument("topic")
    p_hit.add_argument("--today", default=None)

    p_status = sub.add_parser("status", parents=[common], help="Show active study status")
    p_status.add_argument("--today", default=None)
    p_status.add_argument("--json", action="store_true")

    p_due = sub.add_parser("due", parents=[common], help="Pick highest-priority due topic")
    p_due.add_argument("--today", default=None)
    p_due.add_argument("--json", action="store_true")

    p_enq = sub.add_parser("enqueue", parents=[common], help="Enroll topic into active study")
    p_enq.add_argument("topic")
    p_enq.add_argument("--today", default=None)
    p_enq.add_argument("--wip-limit", type=int, default=DEFAULT_WIP_LIMIT)
    p_enq.add_argument("--max-wip", type=int, default=DEFAULT_MAX_WIP)

    p_pass = sub.add_parser("pass", parents=[common], help="Advance topic on pass")
    p_pass.add_argument("topic")
    p_pass.add_argument("--today", default=None)

    p_fail = sub.add_parser("fail", parents=[common], help="Reset topic on fail")
    p_fail.add_argument("topic")
    p_fail.add_argument("--today", default=None)
    p_fail.add_argument("--max-wip", type=int, default=DEFAULT_MAX_WIP)

    p_drop = sub.add_parser("drop", parents=[common], help="Drop topic back to reference")
    p_drop.add_argument("topic")
    p_drop.add_argument("--today", default=None)

    p_arch = sub.add_parser("archive", parents=[common], help="Archive mastered topic")
    p_arch.add_argument("topic")
    p_arch.add_argument("--today", default=None)

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    root = Path(args.root) if getattr(args, "root", None) else None
    state_path = Path(args.state) if getattr(args, "state", None) else None
    today_raw = getattr(args, "today", None)
    today = datetime.date.fromisoformat(today_raw) if today_raw else datetime.date.today()

    try:
        if args.cmd == "hit":
            res = record_hit(args.topic, today, root=root, state_path=state_path)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.cmd == "status":
            st = collect_status(today, root=root)
            if args.json:
                print(json.dumps(st, ensure_ascii=False, indent=2))
            else:
                print(render_status_text(st))
            return 0
        if args.cmd == "due":
            item = pick_due(today, root=root)
            if args.json:
                print(json.dumps(item, ensure_ascii=False))
            elif item:
                label = "mastered" if item["stage"] == "mastered" else "Stage {}".format(item["stage"])
                print("[[{}]] ({}, due {}, {}d overdue)".format(
                    item["topic"], label, item["next_review"], item["overdue_days"]))
            else:
                print("No review items due")
            return 0
        if args.cmd == "enqueue":
            code, msgs = enqueue_topic(args.topic, today, wip_limit=args.wip_limit, max_wip=args.max_wip, root=root)
            for m in msgs:
                print(m)
            return code
        if args.cmd == "pass":
            code, msgs = pass_topic(args.topic, today, root=root)
            for m in msgs:
                print(m)
            return code
        if args.cmd == "fail":
            code, msgs = fail_topic(args.topic, today, max_wip=args.max_wip, root=root)
            for m in msgs:
                print(m)
            return code
        if args.cmd == "drop":
            code, msgs = drop_topic(args.topic, root=root, today=today)
            for m in msgs:
                print(m)
            return code
        if args.cmd == "archive":
            code, msgs = archive_topic(args.topic, root=root, today=today)
            for m in msgs:
                print(m)
            return code
    except (FileNotFoundError, ValueError) as exc:
        print("[ERROR] {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
