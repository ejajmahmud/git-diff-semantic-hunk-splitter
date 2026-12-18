# Git Diff Semantic Hunk Splitter ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="Git Diff Semantic Hunk Splitter Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/git-diff-semantic-hunk-splitter/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/git-diff-semantic-hunk-splitter?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/git-diff-semantic-hunk-splitter/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**Git Diff Semantic Hunk Splitter** is a production-ready developer tool and connector: Splits tangled multi-concern AI unified diffs into atomic commit groups clustered by shared symbols, test coupling, and directory cohesion.

---

## 🚀 Problem Statement

Coding agents often bundle unrelated fixes, test updates, and docs edits into one giant patch, blocking clean code review and selective git cherry-picks.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Diff["Tangled Multi-Concern Diff"] --> Parse["Hunk & Symbol Extractor"]
    Parse --> Sim["Symbol, Test-Pair & Dir Graph"]
    Sim --> Cluster["Union-Find Semantic Clustering"]
    Cluster --> Label["Commit Message Synthesizer"]
    Label --> Emit["Reconstructible Atomic Patches"]
```

---

## 📊 Performance Benchmarks

| Metric | Whole-Patch Commit | File-Per-Commit Split | Semantic Hunk Splitter | Improvement |
|---|---|---|---|---|
| Src + Test Grouping | Tangled with all files | Always split apart | Coupled via stem & imports | **Atomic reviewable PRs** |
| Same-File Mixed Edits | Single giant diff | Impossible (file-level) | Hunk-level symbol clustering | **Splits mixed-concern files** |
| Patch Applicability | Monolithic | Manual split prone | Valid reconstructed diff text | **Ready for git apply** |

---

## 🛠️ Installation & Quickstart

```bash
pip install git_diff_semantic_hunk_splitter
```

### Python API

```python
from git_diff_semantic_hunk_splitter import split_unified_diff

patch = '''diff --git a/src/auth.py b/src/auth.py
--- a/src/auth.py
+++ b/src/auth.py
@@ -1,3 +1,4 @@
 def verify_jwt(token):
+    if not token: return False
     return True
diff --git a/tests/test_auth.py b/tests/test_auth.py
--- a/tests/test_auth.py
+++ b/tests/test_auth.py
@@ -1,2 +1,3 @@
 def test_verify_jwt():
+    assert not verify_jwt("")
     assert verify_jwt("ok")
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1,2 +1,3 @@
 # Project
+Updated install docs.
'''
plan = split_unified_diff(patch)
for g in plan.groups:
    print(g.commit_title, g.files)
```

### CLI Usage

```bash
git-diff-semantic-hunk-splitter --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
