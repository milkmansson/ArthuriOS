#!/usr/bin/env python3
"""The texts of the grown-ups' page, for translating it (arthurios/admin_page/lang/<code>.json).

The page is written in English. A language file maps each English text to its translation;
a text it lacks (or leaves empty) shows in English. Keys starting with "#" are the longer
help texts marked data-t="..." in the HTML (their translation is HTML, keep the <b> tags).
Placeholders in braces ({n}, {word} ...) stay as they are.

    python3 tools/page_strings.py            # how complete each language is
    python3 tools/page_strings.py --missing sv   # the texts Swedish still lacks
    python3 tools/page_strings.py --write    # add the missing keys ("") to every file, drop unused ones
    python3 tools/page_strings.py --new xx   # start a new language file
"""
import ast
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "arthurios" / "admin_page"
LANG_DIR = PAGE / "lang"

JS_STRING = r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
SKIP_SELF = {"script", "style", "svg"}
NOT_ON_PAGE = {"lang.py"}               # its messages go to the log, not to the page
SAME_EVERYWHERE = {"ArthuriOS", "GitHub", "Wikimedia", "Commons", "Openverse", "sv", "dog"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def js_literal(s: str) -> str:
    return ast.literal_eval(s)       # JS and Python agree on the escapes used here


def from_js(path: Path) -> list:
    text = path.read_text(encoding="utf-8")
    out = [js_literal(m) for m in re.findall(r"(?<![\w.$])tr\(\s*" + JS_STRING, text)]
    for m in re.finditer(r"(?<![\w.$])trn\([^,]+,\s*" + JS_STRING + r"\s*,\s*" + JS_STRING, text):
        out += [js_literal(m[1]), js_literal(m[2])]
    return out


class Html(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.source = source
        self.lines = [0]
        for line in source.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))
        self.stack = []                      # (tag, data-t id or None, start offset of the inside)
        self.keys, self.blocks = [], {}

    def pos(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def inside(self):
        return any(t in SKIP_SELF or b for t, b, _ in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if not self.inside():
            for name in ("title", "placeholder", "aria-label"):
                if a.get(name):
                    self.keys.append(a[name])
        if tag in VOID:
            return
        start = self.pos() + len(self.get_starttag_text())
        self.stack.append((tag, a.get("data-t"), start))

    def handle_endtag(self, tag):
        while self.stack:
            t, block, start = self.stack.pop()
            if block:
                self.blocks["#" + block] = re.sub(r"\s+", " ", self.source[start:self.pos()]).strip()
            if t == tag:
                break

    def handle_data(self, data):
        text = re.sub(r"\s+", " ", data).strip()
        if text and not self.inside() and re.search(r"[A-Za-z]", text):
            self.keys.append(text)


def from_html(path: Path):
    p = Html(path.read_text(encoding="utf-8"))
    p.feed(p.source)
    return p.keys, p.blocks


def from_python() -> list:
    """Game descriptions and option names, and the laptop's error messages (as {…} patterns)."""
    out = []
    for path in sorted((ROOT / "arthurios").rglob("*.py")):
        if path.name in NOT_ON_PAGE:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name in ("Option", "Line") and node.args and isinstance(node.args[0], ast.Constant):
                out.append(node.args[0].value)
            elif name == "Game":
                out += [k.value.value for k in node.keywords
                        if k.arg == "about" and isinstance(k.value, ast.Constant)]
            elif name == "ValueError" and node.args:
                a = node.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    out.append(a.value)
                elif isinstance(a, ast.JoinedStr):           # f"..." : the values become {1}, {2} ...
                    parts, n = [], 0
                    for v in a.values:
                        if isinstance(v, ast.Constant):
                            parts.append(v.value)
                        else:
                            n += 1
                            parts.append("{%d}" % n)
                    out.append("".join(parts))
    return [s for s in out if isinstance(s, str) and s.strip()]


def all_texts() -> dict:
    """English text (or #id) -> the English, in page order, without repeats."""
    keys, blocks = [], {}
    for html in ("index.html", "record.html"):
        k, b = from_html(PAGE / html)
        keys += k
        blocks.update(b)
    for js in ("admin.js", "record.js"):
        keys += from_js(PAGE / js)
    keys += from_python()
    out = {k: k for k in keys if k not in SAME_EVERYWHERE}
    out.update(blocks)
    return out


def main():
    texts = all_texts()
    args = sys.argv[1:]
    if args[:1] == ["--new"] and len(args) == 2:
        path = LANG_DIR / f"{args[1]}.json"
        if path.exists():
            sys.exit(f"{path} is there already")
        data = {"_name": "", "_note": "English text -> translation; empty = shown in English"}
        data.update({k: "" for k in texts})
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return print("wrote", path)
    for path in sorted(LANG_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = [k for k in texts if not data.get(k)]
        unused = [k for k in data if not k.startswith("_") and k not in texts]
        print(f"{path.stem}: {len(texts) - len(missing)} of {len(texts)} translated"
              + (f", {len(unused)} no longer used" if unused else ""))
        if args[:1] == ["--missing"] and args[1:] == [path.stem]:
            for k in missing:
                print("   ", json.dumps(k, ensure_ascii=False), "->", json.dumps(texts[k], ensure_ascii=False)
                      if k.startswith("#") else "")
        if args == ["--write"]:
            new = {k: v for k, v in data.items() if k.startswith("_") or k in texts}
            new.update({k: "" for k in missing if k not in new})
            path.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
