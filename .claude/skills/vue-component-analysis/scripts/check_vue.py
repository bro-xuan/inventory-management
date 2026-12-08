#!/usr/bin/env python3
"""Flag common Vue 3 convention issues in .vue files.

Usage: check_vue.py <file-or-directory> [...]
Prints one line per finding (path:line [rule] message) and a per-file summary.
Exit code is 0 when clean, 1 when anything was flagged.
"""
import re
import sys
from pathlib import Path

RULES = [
    ("options-api", re.compile(r"^\s*(data\s*\(\s*\)\s*\{|methods\s*:\s*\{|mounted\s*\(\s*\)\s*\{)"),
     "Options API; migrate to setup() with ref/computed"),
    ("direct-axios", re.compile(r"axios\.(get|post|put|patch|delete)\(\s*['\"`]https?://"),
     "Hardcoded API URL; add a method to api.js"),
    ("console-log", re.compile(r"console\.log\("), "console.log left in component"),
    ("index-key", re.compile(r":key=\"(index|idx|i)\""), "v-for keyed by index; use a stable id"),
    ("var", re.compile(r"\bvar\s+\w+"), "var declaration; use const/let"),
    ("hardcoded-currency", re.compile(r"(?<![\w{])\$\{\{|>\s*\$\{\{|'\$'\s*\+"),
     "Hardcoded $; use formatCurrency from utils/currency.js"),
]

# Plain English text between tags, e.g. <h2>Performance Reports</h2>
HARDCODED_TEXT = re.compile(r">\s*([A-Z][a-z]+(?:\s+[A-Za-z]+)+)\s*<")


def check_file(path: Path) -> list:
    findings = []
    in_template = False
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("<template"):
            in_template = True
        elif line.startswith("</template"):
            in_template = False
        for rule, pattern, message in RULES:
            if pattern.search(line):
                findings.append((n, rule, message))
        if in_template and "{{" not in line:
            m = HARDCODED_TEXT.search(line)
            if m:
                findings.append((n, "i18n", f'Untranslated text "{m.group(1)}"; use t()'))
    return findings


def main(argv: list) -> int:
    if not argv:
        print(__doc__)
        return 2
    files = []
    for arg in argv:
        p = Path(arg)
        files.extend(sorted(p.rglob("*.vue")) if p.is_dir() else [p])

    total = 0
    for f in files:
        findings = check_file(f)
        total += len(findings)
        for n, rule, message in findings:
            print(f"{f}:{n} [{rule}] {message}")
        status = "clean" if not findings else f"{len(findings)} finding(s)"
        print(f"-- {f.name}: {status}")
    print(f"\n{len(files)} file(s) checked, {total} finding(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
