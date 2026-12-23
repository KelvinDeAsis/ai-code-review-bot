"""Which changed files are worth reviewing.

Decided by path and git mode only. Never by content such as a "DO NOT EDIT" header, which a
pull request author could add to hide code from the review.
"""

SUPPORTED = (".py", ".js", ".jsx", ".ts", ".tsx")

_FOLDERS = frozenset(
    ["node_modules", "vendor", "third_party", "dist", "build", "__generated__", "generated"]
)
_SUFFIXES = (
    ".min.js",
    "_pb2.py",
    "_pb2_grpc.py",
    ".generated.ts",
    ".generated.tsx",
    ".generated.js",
    ".d.ts",
)
_REGULAR_MODES = ("100644", "100755")
_OTHER_MODES = {"120000": "symbolic link", "160000": "submodule"}


def skip_reason(path: str, mode: str) -> str | None:
    """Why a file of a supported type is deliberately not reviewed, or None to review it."""
    if mode and mode not in _REGULAR_MODES:
        return _OTHER_MODES.get(mode, "not a regular file")
    if _FOLDERS.intersection(path.split("/")[:-1]):
        return "generated or vendored folder"
    if path.endswith(_SUFFIXES):
        return "generated file name"
    return None
