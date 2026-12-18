"""Unit tests for git-diff-semantic-hunk-splitter."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from git_diff_semantic_hunk_splitter import (
    DiffSplitError,
    SplitterConfig,
    extract_hunk_symbols,
    split_unified_diff,
)
from git_diff_semantic_hunk_splitter.cli import main as cli_main


class TestGitDiffSemanticHunkSplitter(unittest.TestCase):
    def test_couples_source_and_matching_test_while_separating_docs(self) -> None:
        diff = """diff --git a/src/cache.py b/src/cache.py
--- a/src/cache.py
+++ b/src/cache.py
@@ -1,2 +1,3 @@ def evict_lru(store):
+    store.pop_oldest()
     return len(store)
diff --git a/tests/test_cache.py b/tests/test_cache.py
--- a/tests/test_cache.py
+++ b/tests/test_cache.py
@@ -1,2 +1,3 @@ def test_evict_lru():
+    assert evict_lru(store) == 0
diff --git a/docs/guide.md b/docs/guide.md
--- a/docs/guide.md
+++ b/docs/guide.md
@@ -1,2 +1,3 @@
 # Guide
+Added deployment notes.
"""
        plan = split_unified_diff(diff)
        self.assertEqual(plan.group_count, 2)
        self.assertEqual(plan.groups[0].files, ("src/cache.py", "tests/test_cache.py"))
        self.assertEqual(plan.groups[1].files, ("docs/guide.md",))
        self.assertEqual(plan.groups[1].kind, "docs")

    def test_splits_unrelated_hunks_inside_same_file(self) -> None:
        diff = """diff --git a/app/service.py b/app/service.py
--- a/app/service.py
+++ b/app/service.py
@@ -10,2 +10,3 @@ def process_payment(invoice_id):
+    charge_gateway(invoice_id)
@@ -80,2 +81,3 @@ def rotate_audit_logs(archive_dir):
+    compress_archive(archive_dir)
"""
        plan = split_unified_diff(diff)
        self.assertEqual(plan.total_hunks, 2)
        self.assertEqual(plan.group_count, 2)

    def test_shared_symbol_merges_cross_file_hunks(self) -> None:
        diff = """diff --git a/core/router.py b/core/router.py
--- a/core/router.py
+++ b/core/router.py
@@ -4,2 +4,3 @@ def dispatch_event():
+    quota_guard_check(tenant_id)
diff --git a/middleware/limits.py b/middleware/limits.py
--- a/middleware/limits.py
+++ b/middleware/limits.py
@@ -1,2 +1,3 @@
+def quota_guard_check(tenant_id):
     return True
"""
        plan = split_unified_diff(diff)
        self.assertEqual(plan.group_count, 1)
        self.assertIn("quota_guard_check", plan.groups[0].shared_symbols)
        self.assertIn("diff --git a/core/router.py", plan.groups[0].patch_text)

    def test_max_groups_cap_and_symbol_extractor(self) -> None:
        syms = extract_hunk_symbols("@@ -1,2 +1,3 @@ def parse_token():", ["+    validate_claims(payload)"])
        self.assertIn("parse_token", syms)
        self.assertIn("validate_claims", syms)
        diff = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1 +1 @@
-alpha_func()
+alpha_func(1)
diff --git a/b.py b/b.py
--- a/b.py
+++ b/b.py
@@ -1 +1 @@
-beta_func()
+beta_func(2)
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""
        plan = split_unified_diff(diff, config=SplitterConfig(max_groups=2))
        self.assertLessEqual(plan.group_count, 2)

    def test_empty_or_invalid_diff_raises(self) -> None:
        with self.assertRaises(DiffSplitError):
            split_unified_diff("")
        with self.assertRaises(DiffSplitError):
            split_unified_diff("not a unified diff")

    def test_cli_demo_and_input_file(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo"])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertTrue(out["demo"])
        self.assertGreaterEqual(out["plan"]["group_count"], 2)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "changes.diff"
            p.write_text(
                "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-foo()\n+foo(1)\n",
                encoding="utf-8",
            )
            res = io.StringIO()
            with redirect_stdout(res):
                rc2 = cli_main(["--input", str(p)])
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(res.getvalue())["group_count"], 1)
