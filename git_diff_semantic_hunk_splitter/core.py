"""Core hunk parser, symbol-coupling graph, and atomic unified-diff reconstructor."""
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple


class DiffSplitError(ValueError):
    """Raised when unified diff text is empty or invalid."""


@dataclass(frozen=True)
class SplitterConfig:
    """Clustering weights and thresholds for semantic hunk grouping."""

    coupling_threshold: float = 0.55
    symbol_weight: float = 0.65
    test_pair_weight: float = 0.85
    same_dir_weight: float = 0.25
    max_groups: Optional[int] = None


@dataclass(frozen=True)
class DiffHunk:
    """Parsed unified diff hunk with extracted semantic symbols."""

    hunk_id: int
    file_path: str
    old_header: str
    new_header: str
    hunk_header: str
    body_lines: Tuple[str, ...]
    symbols: FrozenSet[str]
    kind: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hunk_id": self.hunk_id,
            "file_path": self.file_path,
            "hunk_header": self.hunk_header,
            "kind": self.kind,
            "symbols": sorted(self.symbols),
        }


@dataclass(frozen=True)
class CommitGroup:
    """Cluster of semantically related hunks plus reconstructed unified patch."""

    group_id: str
    commit_title: str
    kind: str
    files: Tuple[str, ...]
    hunk_ids: Tuple[int, ...]
    shared_symbols: Tuple[str, ...]
    patch_text: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group_id": self.group_id,
            "commit_title": self.commit_title,
            "kind": self.kind,
            "files": list(self.files),
            "hunk_ids": list(self.hunk_ids),
            "shared_symbols": list(self.shared_symbols),
            "patch_text": self.patch_text,
        }


@dataclass(frozen=True)
class DiffSplitPlan:
    """Full split plan containing atomic commit groups."""

    total_hunks: int
    group_count: int
    groups: Tuple[CommitGroup, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_hunks": self.total_hunks,
            "group_count": self.group_count,
            "groups": [g.to_dict() for g in self.groups],
        }


IDENT_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]{3,})\b")
HUNK_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+\d+(?:,\d+)?\s+@@(.*)$")
STOPWORDS = {
    "self", "true", "false", "none", "return", "import", "from", "class",
    "async", "await", "yield", "raise", "except", "finally", "while", "with",
    "assert", "assertequal", "asserttrue", "assertfalse", "const", "function",
    "export", "default", "string", "number", "object", "list", "dict", "tuple",
}
DOC_EXTS = {".md", ".rst", ".txt", ".adoc"}
CFG_EXTS = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}


def _classify_path(path: str) -> str:
    p = PurePosixPath(path.replace("\\", "/"))
    name = p.name.lower()
    if (
        "tests/" in f"/{path.lower()}"
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
    ):
        return "test"
    if p.suffix.lower() in DOC_EXTS:
        return "docs"
    if p.suffix.lower() in CFG_EXTS:
        return "chore"
    return "code"


def _stem_base(path: str) -> str:
    stem = PurePosixPath(path.replace("\\", "/")).stem.lower()
    for prefix in ("test_",):
        if stem.startswith(prefix):
            stem = stem[len(prefix):]
    for suffix in ("_test", ".test", ".spec"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
    return stem


def extract_hunk_symbols(hunk_header: str, body_lines: Sequence[str]) -> FrozenSet[str]:
    """Extract normalized non-trivial identifier symbols from a hunk header and changed lines."""
    syms: Set[str] = set()
    m = HUNK_RE.match(hunk_header)
    if m and m.group(1):
        for tok in IDENT_RE.findall(m.group(1)):
            low = tok.lower()
            if low not in STOPWORDS:
                syms.add(low)
    for ln in body_lines:
        if ln.startswith(("+", "-")) or ln.startswith(" "):
            content = ln[1:] if ln[:1] in ("+", "-", " ") else ln
            for tok in IDENT_RE.findall(content):
                low = tok.lower()
                if low not in STOPWORDS and not low.startswith("test_"):
                    syms.add(low)
                elif low.startswith("test_") and len(low) > 6:
                    syms.add(low[5:])
    return frozenset(syms)


def _parse_hunks(diff_text: str) -> List[DiffHunk]:
    hunks: List[DiffHunk] = []
    file_path = ""
    old_hdr = ""
    new_hdr = ""
    hunk_hdr = ""
    body: List[str] = []
    hid = 0

    def _flush() -> None:
        nonlocal hid, hunk_hdr, body
        if hunk_hdr and file_path:
            hid += 1
            hunks.append(
                DiffHunk(
                    hunk_id=hid,
                    file_path=file_path,
                    old_header=old_hdr or f"--- a/{file_path}",
                    new_header=new_hdr or f"+++ b/{file_path}",
                    hunk_header=hunk_hdr,
                    body_lines=tuple(body),
                    symbols=extract_hunk_symbols(hunk_hdr, body),
                    kind=_classify_path(file_path),
                )
            )
        hunk_hdr = ""
        body = []

    for ln in diff_text.splitlines():
        if ln.startswith("diff --git "):
            _flush()
            parts = ln.split()
            file_path = parts[3][2:] if len(parts) >= 4 and parts[3].startswith("b/") else (parts[-1] if parts else "")
            old_hdr = f"--- a/{file_path}"
            new_hdr = f"+++ b/{file_path}"
        elif ln.startswith("--- "):
            if hunk_hdr:
                _flush()
            old_hdr = ln
            src = ln[4:].strip()
            if not file_path and src != "/dev/null":
                file_path = src[2:] if src.startswith("a/") else src
        elif ln.startswith("+++ "):
            new_hdr = ln
            dst = ln[4:].strip()
            if dst != "/dev/null":
                file_path = dst[2:] if dst.startswith("b/") else dst
        elif HUNK_RE.match(ln):
            _flush()
            hunk_hdr = ln
        elif hunk_hdr:
            body.append(ln)
    _flush()
    return hunks


def _coupling_score(a: DiffHunk, b: DiffHunk, cfg: SplitterConfig) -> float:
    if a.kind in ("docs", "chore") and b.kind not in (a.kind,) and not (a.symbols & b.symbols):
        return 0.0
    if b.kind in ("docs", "chore") and a.kind not in (b.kind,) and not (a.symbols & b.symbols):
        return 0.0

    score = 0.0
    shared = a.symbols & b.symbols
    if shared:
        denom = max(1, min(len(a.symbols), len(b.symbols)))
        jaccard_like = len(shared) / float(denom)
        score += cfg.symbol_weight * min(1.0, jaccard_like + (0.25 if len(shared) >= 1 else 0.0))

    if {a.kind, b.kind} == {"code", "test"} and _stem_base(a.file_path) == _stem_base(b.file_path):
        score += cfg.test_pair_weight

    if a.kind == b.kind and a.file_path == b.file_path:
        # Same file hunks stay together only if sharing symbols or same docs/chore category
        if shared or a.kind in ("docs", "chore"):
            score += 0.6

    dir_a = str(PurePosixPath(a.file_path.replace("\\", "/")).parent)
    dir_b = str(PurePosixPath(b.file_path.replace("\\", "/")).parent)
    if dir_a == dir_b and a.kind == b.kind:
        score += cfg.same_dir_weight
    return score


def _render_patch(cluster: Sequence[DiffHunk]) -> str:
    by_file: Dict[str, List[DiffHunk]] = {}
    for h in cluster:
        by_file.setdefault(h.file_path, []).append(h)
    chunks: List[str] = []
    for fpath in sorted(by_file):
        fhunks = sorted(by_file[fpath], key=lambda x: x.hunk_id)
        chunks.append(f"diff --git a/{fpath} b/{fpath}")
        chunks.append(fhunks[0].old_header)
        chunks.append(fhunks[0].new_header)
        for h in fhunks:
            chunks.append(h.hunk_header)
            chunks.extend(h.body_lines)
    return "\n".join(chunks) + "\n"


def _make_commit_title(cluster: Sequence[DiffHunk], shared: Sequence[str]) -> Tuple[str, str]:
    kinds = {h.kind for h in cluster}
    if kinds == {"docs"}:
        prefix = "docs"
    elif kinds == {"chore"}:
        prefix = "chore"
    elif kinds == {"test"}:
        prefix = "test"
    else:
        prefix = "feat"
    stems = sorted({_stem_base(h.file_path) for h in cluster if _stem_base(h.file_path)})
    scope = stems[0] if len(stems) == 1 else (PurePosixPath(cluster[0].file_path).parent.name or "core")
    detail = ", ".join(shared[:3]) if shared else ", ".join(PurePosixPath(h.file_path).name for h in cluster[:2])
    return prefix, f"{prefix}({scope}): update {detail}"


def split_unified_diff(diff_text: str, config: Optional[SplitterConfig] = None) -> DiffSplitPlan:
    """Split a multi-concern unified git diff into semantically cohesive commit groups."""
    if not isinstance(diff_text, str) or not diff_text.strip():
        raise DiffSplitError("diff_text must be a non-empty string")
    cfg = config or SplitterConfig()
    hunks = _parse_hunks(diff_text)
    if not hunks:
        raise DiffSplitError("No unified diff hunks found")

    n = len(hunks)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    pairs: List[Tuple[float, int, int]] = []
    for i in range(n):
        for j in range(i + 1, n):
            sc = _coupling_score(hunks[i], hunks[j], cfg)
            pairs.append((sc, i, j))
            if sc >= cfg.coupling_threshold:
                union(i, j)

    # Optional cap on max_groups by merging strongest remaining cross-cluster pairs
    if cfg.max_groups is not None and cfg.max_groups >= 1:
        for _, i, j in sorted(pairs, reverse=True):
            roots = {find(k) for k in range(n)}
            if len(roots) <= cfg.max_groups:
                break
            union(i, j)

    clusters_map: Dict[int, List[DiffHunk]] = {}
    for i, h in enumerate(hunks):
        clusters_map.setdefault(find(i), []).append(h)

    ordered_clusters = sorted(clusters_map.values(), key=lambda c: min(h.hunk_id for h in c))
    groups: List[CommitGroup] = []
    for idx, cluster in enumerate(ordered_clusters, start=1):
        sym_counts: Dict[str, int] = {}
        for h in cluster:
            for s in h.symbols:
                sym_counts[s] = sym_counts.get(s, 0) + 1
        shared = sorted([s for s, c in sym_counts.items() if c > 1] or list(sym_counts.keys()))
        kind, title = _make_commit_title(cluster, shared)
        groups.append(
            CommitGroup(
                group_id=f"group-{idx}",
                commit_title=title,
                kind=kind,
                files=tuple(sorted({h.file_path for h in cluster})),
                hunk_ids=tuple(h.hunk_id for h in cluster),
                shared_symbols=tuple(shared[:8]),
                patch_text=_render_patch(cluster),
            )
        )

    return DiffSplitPlan(total_hunks=n, group_count=len(groups), groups=tuple(groups))
