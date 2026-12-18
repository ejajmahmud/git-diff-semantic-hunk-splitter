"""CLI entrypoint for git-diff-semantic-hunk-splitter."""
import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .core import DiffSplitError, SplitterConfig, split_unified_diff


def _demo_diff() -> str:
    return """diff --git a/src/billing.py b/src/billing.py
--- a/src/billing.py
+++ b/src/billing.py
@@ -10,3 +10,4 @@ def compute_invoice(subtotal, discount_rate):
     total = subtotal * (1.0 - discount_rate)
+    if total < 0: raise ValueError("negative invoice")
     return round(total, 2)
@@ -42,2 +43,3 @@ def format_currency(cents):
     return f"${cents / 100:.2f}"
+    # preserve trailing zeros
diff --git a/tests/test_billing.py b/tests/test_billing.py
--- a/tests/test_billing.py
+++ b/tests/test_billing.py
@@ -5,2 +5,3 @@ def test_compute_invoice_guard():
     assert compute_invoice(100, 0.1) == 90.0
+    assert compute_invoice(100, 0.0) == 100.0
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1,2 +1,3 @@
 # Billing Service
+Documented invoice validation rules.
"""


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="git-diff-semantic-hunk-splitter", description="Split tangled unified diffs into atomic commit groups.")
    parser.add_argument("--demo", action="store_true", help="Run built-in multi-concern diff splitting demo")
    parser.add_argument("--input", type=str, help="Path to .diff/.patch file or JSON {diff: '...'}")
    parser.add_argument("--max-groups", type=int, default=None, help="Optional upper bound on emitted commit groups")
    args = parser.parse_args(argv)

    cfg = SplitterConfig(max_groups=args.max_groups)

    if args.demo:
        plan = split_unified_diff(_demo_diff(), config=cfg)
        print(json.dumps({"demo": True, "plan": plan.to_dict()}, indent=2))
        return 0

    if not args.input:
        parser.error("Provide --input <diff_or_json> or --demo")

    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        diff_text = str(json.loads(raw)["diff"]) if raw.lstrip().startswith("{") else raw
        plan = split_unified_diff(diff_text, config=cfg)
    except (OSError, KeyError, ValueError, json.JSONDecodeError, DiffSplitError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(plan.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
