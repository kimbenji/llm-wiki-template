import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

LIVE = Path(__file__).resolve().parents[2]
TODAY = datetime.date(2026, 10, 25)
THURSDAY = datetime.date(2026, 10, 22)
LINT = "_tools/wiki_lint.py"
STUDY = "_tools/study_tracker.py"
HOOK = "_tools/hooks/wiki_hook.py"
SCRIPTS = (LINT, STUDY, HOOK, "_tools/wiki_config.py", "_tools/wiki_config.json", "_tools/git_sync.py", "_tools/hooks/pre_commit_guard.py")
TEMPLATE = "3. Resources/39. Templates/daily-note-template.md"
FILLER = 100
OPEN = {}


def nfc(text):
    return unicodedata.normalize("NFC", text)


def nfd(text):
    return unicodedata.normalize("NFD", text)


def back(today, days):
    return today - datetime.timedelta(days=days)


def stamp(today, days=0):
    return datetime.datetime.combine(back(today, days), datetime.time(12)).timestamp()


def set_mtime(path, when):
    os.utime(path, (when, when))


def put(root, rel, text, when=None):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if when is not None:
        set_mtime(path, when)
    return path


def quote(text):
    return '"{}"'.format(text)


def front(fields):
    lines = ["---"]
    for key, value in fields.items():
        if isinstance(value, list):
            lines.append(key + ":")
            lines += ["  - " + item for item in value]
        else:
            lines.append("{}: {}".format(key, value))
    lines.append("---")
    return "\n".join(lines) + "\n"


def wiki_front(kind, today, extra=None):
    fields = {"created": quote("2026-04-16"), "updated": quote(today.isoformat()), "type": kind}
    fields.update(extra or {})
    return front(fields)


def topic_spec(name, **over):
    spec = dict(name=name, created="2026-09-01", confidence="medium", origin=None, sources=[],
                callout="> Source: local note", detail=[], judgment=None, extra={}, unverified=None)
    spec.update(over)
    return spec


def base_topics():
    return [
        topic_spec("topic-a", created="2026-06-10", confidence="high", sources=["[[café-note]]"],
                   callout="> Source: [[café-note]]"),
        topic_spec("topic-b", created="2026-07-10", confidence="high", sources=["[[qa]]"],
                   callout="> Source: [[qa]]"),
        topic_spec("topic-c", created="2026-09-10", origin="borrowed", sources=["https://example.com/c"],
                   callout="> Source: https://example.com/c", detail=["See note [[ws]]"]),
        topic_spec("topic-d", created="2026-10-20", confidence="high", origin="mine", sources=["[[café-note]]"],
                   callout="> Source: [[café-note]]", judgment=["My judgment prose", "", "> Source: [[café-note]]"]),
        topic_spec("topic-e", created="2026-09-15", origin="borrowed", sources=["https://example.com/e"],
                   callout="> Source: https://example.com/e", judgment=["Unattributed judgment prose"]),
        topic_spec("topic-f", created="2026-10-21", origin="borrowed", sources=["https://example.com/f"],
                   callout="> Source: https://example.com/f",
                   detail=["Currently 12 items", "Ref https://example.com/commit/abc1234def5678", "Hash `abc1234`"]),
    ]


def topic(base, **over):
    spec = next(s for s in base_topics() if s["name"] == base)
    return dict(spec, **over)


def topic_front(spec, today):
    fields = {"created": quote(spec["created"]), "updated": quote(today.isoformat()), "type": "topic",
              "confidence": spec["confidence"]}
    if spec["origin"]:
        fields["origin"] = spec["origin"]
    fields.update(spec["extra"])
    fields["tags"] = ["domain/test"]
    fields["sources"] = [quote(s) for s in spec["sources"]]
    return front(fields)


def topic_body(spec):
    lines = ["", "# " + spec["name"], "", "> Test topic", "", "## Summary", "", "- Summary bullet", "",
             "## Details", "", spec["callout"], ""]
    lines += spec["detail"]
    lines += ["Filler line {}".format(i) for i in range(FILLER)]
    if spec["judgment"]:
        lines += ["", "## My Judgment", ""] + spec["judgment"]
    if spec["unverified"] is not None:
        lines += ["", "## Unverified Claims", ""] + spec["unverified"]
    lines += ["", "## Sources", "", "- Source list", "", "## Related Topics", "", "- None", ""]
    return "\n".join(lines)


def render_topic(spec, today):
    return topic_front(spec, today) + topic_body(spec)


def write_topic(root, today, spec):
    return put(root, "_wiki/{}.md".format(spec["name"]), render_topic(spec, today), stamp(today))


def index_page(today, names):
    lines = ["", "# LLM Wiki Index", "", "## Operations & Schema", "", "- [[_schema]]", "- [[_session-log]]", "",
             "## MOC", "", "- [[moc-test]]", "", "## Digest", "", "- [[digest-2026-08]]", "", "## Topic Pages", ""]
    lines += ["- [[{}]]".format(n) for n in names] + [""]
    return wiki_front("index", today) + "\n".join(lines)


def moc_page(today, names):
    lines = ["", "# MOC Test", ""] + ["- [[{}]]".format(n) for n in names] + [""]
    return wiki_front("moc", today, {"tags": ["domain/test"]}) + "\n".join(lines)


def digest_page(today):
    extra = {"covers": '["2026-06", "2026-07"]', "tags": ["domain/test"]}
    return wiki_front("digest", today, extra) + "\n# Digest 2026-08\n\nOne-line summary\n"


def log_page(today):
    entries = ["- **{}** | test | old entry".format(back(today, 31).isoformat()),
               "- **{}** | test | recent entry".format(back(today, 29).isoformat())]
    return wiki_front("log", today) + "\n# Session Log\n\n" + "\n".join(entries) + "\n"


class Builder:
    def __init__(self, root, today):
        self.root = root
        self.today = today

    def put(self, rel, text, days=0):
        return put(self.root, rel, text, stamp(self.today, days))


def build_wiki(b):
    names = [s["name"] for s in base_topics()]
    b.put("_wiki/_index.md", index_page(b.today, names))
    b.put("_wiki/_schema.md", wiki_front("schema", b.today) + "\nTest schema line\n")
    b.put("_wiki/moc-test.md", moc_page(b.today, names))
    b.put("_wiki/_session-log.md", log_page(b.today))
    b.put("_wiki/digest-2026-08.md", digest_page(b.today))
    for spec in base_topics():
        b.put("_wiki/{}.md".format(spec["name"]), render_topic(spec, b.today))


def daily_rel(today, days):
    day = back(today, days)
    return "6. Daily/{}/{}.md".format(day.strftime("%Y-%m"), day.isoformat())


def daily_front(today, days):
    return front({"created": quote(back(today, days).isoformat()), "tags": ["domain/knowledge-management"]})


def dss_block():
    lines = ["<!-- dss:auto:10:start -->", "##### 10:00", "- 10:05 Auto summary line", "Auto body line",
             "<!-- dss:auto:10:end -->", ""]
    return "\n".join(lines)


def live_template():
    return "# Daily\n\n## Todo\n"


def template_daily(today, days):
    return live_template().replace("{{date:YYYY-MM-DD}}", back(today, days).isoformat())


def build_dailies(b):
    b.put(daily_rel(b.today, 1), daily_front(b.today, 1) + dss_block(), 1)
    b.put(daily_rel(b.today, 2), daily_front(b.today, 2) + "Recall: [[topic-d]]\n", 2)
    b.put(daily_rel(b.today, 3), template_daily(b.today, 3) + "\n- Human-authored line\n", 3)


def human_note(line):
    return front({"created": quote("2026-10-01")}) + line + "\n"


def build_notes(b):
    # Deliberately store NFD-decomposed Unicode filenames to verify macOS APFS/HFS+ normalization
    b.put("raw/" + nfd("café-note") + ".md", human_note("Human-authored raw note"), 1)
    b.put("raw/" + nfd("résumé-dir") + "/note-nfd-dir.md", human_note("Human line in NFD subfolder"), 0)
    b.put("raw/note-res.md", human_note("Human line in raw folder"), 0)
    b.put("raw/llm-note.md", front({"written-by": "llm"}) + "LLM-authored line\n", 0)
    b.put("raw/old.md", "Old note\n", 15)
    b.put("raw/sig-qa.md", front({"created": quote("2026-10-20")}) + "## Question\n\n> q\n\n## Answer\n\n> a\n", 0)
    b.put("raw/marked-qa.md", front({"written-by": "llm"}) + "## Question\n\n> q\n", 0)


def build_support(b):
    b.put("_sources-llm/qa.md", "Q&A summary\n", 1)
    b.put("_workspace/ws.md", "Workspace artifact\n", 1)
    b.put("leak.md", "Note leaked in root\n", 0)
    b.put("AGENTS.md", "# Instructions\n\nOne line\n", 0)


def copy_scripts(root):
    for rel in SCRIPTS:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LIVE / rel, target)


def make_vault(today):
    holder = tempfile.TemporaryDirectory(prefix="wikivault-")
    root = Path(holder.name).resolve()
    OPEN[str(root)] = holder
    copy_scripts(root)
    b = Builder(root, today)
    build_wiki(b)
    build_dailies(b)
    build_notes(b)
    build_support(b)
    return root


def drop_vault(root):
    holder = OPEN.pop(str(root), None)
    if holder is not None:
        holder.cleanup()


def child_env():
    return dict(os.environ, LC_ALL="en_US.UTF-8", LANG="en_US.UTF-8")


def run(root, script, args=(), stdin=""):
    cmd = [sys.executable, "-I", "-B", str(root / script)] + list(args)
    return subprocess.run(cmd, cwd=str(root), input=stdin, capture_output=True, encoding="utf-8",
                          env=child_env(), timeout=120)


def checked_stdout(proc):
    if proc.returncode != 0 or proc.stderr:
        raise AssertionError("exit {}\nstdout: {}\nstderr: {}".format(proc.returncode, proc.stdout, proc.stderr))
    return proc.stdout


def lint_json(root, today=TODAY):
    return json.loads(checked_stdout(run(root, LINT, ["--json", "--today", today.isoformat()])))


def lint_changed(root, paths, today=TODAY):
    return checked_stdout(run(root, LINT, ["--changed"] + list(paths) + ["--today", today.isoformat()]))


def hook(root, event, payload):
    return checked_stdout(run(root, HOOK, [event], json.dumps(payload)))


def tool_payload(root, sid, tool, rel, **fields):
    return {"session_id": sid, "tool_name": tool, "tool_input": dict(fields, file_path=str(root / rel))}


def findings(data, code, page=None):
    return [f for f in data["findings"] if f["code"] == code and (page is None or f["page"] == page)]


def single(data, code, page):
    hits = findings(data, code, page)
    if len(hits) != 1:
        raise AssertionError("{} on {}: {}".format(code, page, hits))
    return hits[0]


def severities(data, page):
    return sorted(set(f["sev"] for f in data["findings"] if f["page"] == page))


def queue_entry(data, name):
    names = [q["name"] for q in data["stats"]["queue"]]
    if names.count(name) != 1:
        raise AssertionError("queue entry {!r} not unique in {}".format(name, names))
    return data["stats"]["queue"][names.index(name)]


class VaultCase(unittest.TestCase):
    def setUp(self):
        self.vault = make_vault(TODAY)
        self.addCleanup(drop_vault, self.vault)

    def lint_json(self, today=TODAY):
        return lint_json(self.vault, today)

    def rewrite_topic(self, base, **over):
        return write_topic(self.vault, TODAY, topic(base, **over))
