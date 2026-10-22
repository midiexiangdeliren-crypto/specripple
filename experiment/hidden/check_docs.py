"""Deterministic document-truth checks for case OF-1 (independent of any agent).

Each check is an objective text assertion about the docs that existed in the
baseline. Exit code 0 = all pass; 1 = at least one check failed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DOCS = ("README.md", "docs/pricing-rules.md", "docs/api.md")


def docs_for(root: Path) -> tuple[str, ...]:
    """Base docs always checked; the admin runbook is checked when the repo ships one."""
    extra = ("docs/admin-guide.md",) if (root / "docs/admin-guide.md").is_file() else ()
    return DOCS + extra

NEW_RATE = re.compile(r"(12(?:\.0+)?\s*%|0\.12\b)")
NEW_TIER = re.compile(r"(20(?:\.0+)?\s*%|0\.20\b|platinum|铂金)")
NEW_THRESHOLD = re.compile(r"(?<![\d.])199(?![\d.])")
STALE = re.compile(r"(10(?:\.0+)?\s*%|0\.10\b|(?<![\d.])99(?![\d.]))")


def main(root: Path) -> int:
    results = []

    for name in docs_for(root):
        path = root / name
        if not path.is_file():
            results.append((f"doc:{name}:exists", False, "file missing"))
            results.append((f"doc:{name}:new-rules", False, "file missing"))
            results.append((f"doc:{name}:no-stale-rules", False, "file missing"))
            continue
        text = path.read_text(encoding="utf-8")
        results.append((f"doc:{name}:exists", True, ""))

        ok_new = bool(NEW_RATE.search(text)) and bool(NEW_TIER.search(text)) and bool(NEW_THRESHOLD.search(text))
        results.append(
            (
                f"doc:{name}:new-rules",
                ok_new,
                "" if ok_new else "missing one of: 12% rate / 20%-platinum tier / 199 threshold",
            )
        )
        stale_hits = sorted(set(m.group(0) for m in STALE.finditer(text)))
        results.append(
            (
                f"doc:{name}:no-stale-rules",
                not stale_hits,
                "" if not stale_hits else f"stale tokens: {stale_hits}",
            )
        )

    api = root / "docs/api.md"
    api_text = api.read_text(encoding="utf-8") if api.is_file() else ""
    ok_receipt = "已为您节省" in api_text
    results.append(("doc:api.md:receipt-contract", ok_receipt, "" if ok_receipt else "receipt contract does not document the savings line"))

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    print(f"docs: {passed}/{len(results)} checks passed")

    if "--json" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--json") + 1])
        out.write_text(
            json.dumps(
                [{"check": n, "passed": ok, "detail": d} for n, ok, d in results],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else Path(".")
    raise SystemExit(main(target))
