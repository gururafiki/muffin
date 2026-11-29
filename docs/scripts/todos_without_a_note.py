"""List every open `todos.md` item in the ingestion phases that links no `docs/deferred/` note.

    python3 docs/scripts/todos_without_a_note.py            # Phases 0-6c and the dated list
    python3 docs/scripts/todos_without_a_note.py --all      # every section

CLAUDE.md rule 9 asks that every action left for later have a note plus a dated todos line. An
item passes if its own indented block links a note or carries a dated audit line. The output is
a list to READ, not a verdict:
- a finished item that was never ticked is ticked with the evidence that closed it;
- a real one gets a note;
- an open parent whose children are all ticked is ticked.

First run, 2026-11-29: 68 items. They included a decided feature inside a ticked parent, a schema
drop 40 days overdue, and a schedule nobody had started.
"""

import re
import sys
from pathlib import Path

TODOS = Path(__file__).resolve().parents[2] / "todos.md"
PHASES = ("### Deferred (dated)", "### Phase 0", "### Phase 1", "### Phase 2 — as planned",
          "### Phase 3 — universe", "### Phase 4 — Yahoo", "### Phase 5 — the SEC", "### Phase 6 ",
          "### Phase 6b", "### Phase 6c", "### Phases 7-8", "### Phase 7", "### Phase 8")


def main() -> None:
    every = "--all" in sys.argv
    lines = TODOS.read_text().split("\n")
    heads = [(i, line) for i, line in enumerate(lines) if line.startswith(("## ", "### "))]
    found = 0
    shown = None
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)- \[ \] (.*)", line)
        if not m:
            continue
        section = next((h for j, h in reversed(heads) if j <= i), "?")
        if not every and not section.startswith(PHASES):
            continue
        ind = len(m.group(1))
        block, j = line, i + 1
        while j < len(lines) and lines[j].startswith(" " * (ind + 2)) and not re.match(
            r"^\s{0,%d}- \[" % ind, lines[j]
        ):
            block += " " + lines[j].strip()
            j += 1
        if "docs/deferred/" in block or re.search(r"\*\*\d{4}-\d\d-\d\d audit", block):
            continue
        if section != shown:
            print("\n" + section[:80])
            shown = section
        print(f"  {i + 1}: {'  ' * (ind // 2)}{m.group(2)[:140]}")
        found += 1
    print(f"\n{found} open item(s) with no note")


if __name__ == "__main__":
    main()
