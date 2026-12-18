"""Git Diff Semantic Hunk Splitter: clusters tangled unified diffs into atomic commit groups."""
from .core import (
    CommitGroup,
    DiffHunk,
    DiffSplitError,
    DiffSplitPlan,
    SplitterConfig,
    extract_hunk_symbols,
    split_unified_diff,
)

__version__ = "0.1.0"
__all__ = [
    "CommitGroup",
    "DiffHunk",
    "DiffSplitError",
    "DiffSplitPlan",
    "SplitterConfig",
    "extract_hunk_symbols",
    "split_unified_diff",
]
