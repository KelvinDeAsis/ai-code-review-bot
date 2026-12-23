import pytest

from reviewbot.filters import skip_reason


@pytest.mark.parametrize(
    "path",
    [
        "node_modules/a.js",
        "web/vendor/a.py",
        "third_party/x/a.ts",
        "dist/a.js",
        "a/build/a.py",
        "src/__generated__/q.ts",
        "generated/a.tsx",
    ],
)
def test_generated_or_vendored_folders_are_skipped(path):
    assert "generated or vendored folder" in skip_reason(path, "100644")


@pytest.mark.parametrize(
    "path",
    [
        "a.min.js",
        "p/x_pb2.py",
        "x_pb2_grpc.py",
        "q.generated.ts",
        "q.generated.tsx",
        "q.generated.js",
        "types/a.d.ts",
    ],
)
def test_generated_file_names_are_skipped(path):
    assert "generated file name" in skip_reason(path, "100644")


@pytest.mark.parametrize(
    "path",
    [
        "distance.py",
        "builder/a.py",
        "src/vendors/a.js",
        "a/build.py",
        "vendor.ts",
        "admin.js",
        "pb2.py",
        "generated.ts",
        "add.ts",
    ],
)
def test_near_misses_are_reviewed(path):
    assert skip_reason(path, "100644") is None


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("120000", "symbolic link"), ("160000", "submodule"), ("040000", "not a regular file")],
)
def test_only_regular_files_are_reviewed(mode, expected):
    assert expected in skip_reason("a.py", mode)


@pytest.mark.parametrize("mode", ["100644", "100755", ""])
def test_regular_or_unknown_mode_is_reviewed(mode):
    assert skip_reason("a.py", mode) is None
