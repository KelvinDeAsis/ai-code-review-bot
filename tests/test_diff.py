from reviewbot.diff import parse_patch, right_side_lines


def test_added_and_context_lines_get_right_side_numbers():
    patch = "@@ -1,3 +1,3 @@\n a\n-b\n+B\n c"
    assert right_side_lines(patch) == {1: "a", 2: "B", 3: "c"}


def test_several_hunks_restart_numbering_from_each_header():
    patch = "@@ -1 +1,2 @@\n a\n+b\n@@ -10,2 +11,2 @@ def f():\n x\n+y"
    assert right_side_lines(patch) == {1: "a", 2: "b", 11: "x", 12: "y"}


def test_no_newline_marker_is_not_a_line():
    patch = "@@ -1 +1 @@\n-a\n\\ No newline at end of file\n+b\n\\ No newline at end of file"
    assert right_side_lines(patch) == {1: "b"}


def test_new_file():
    assert right_side_lines("@@ -0,0 +1,2 @@\n+one\n+two") == {1: "one", 2: "two"}


def test_missing_or_empty_patch():
    assert right_side_lines(None) == {}
    assert right_side_lines("") == {}


def test_only_newlines_split_lines():
    # A form feed or U+2028 inside a source line must not shift later numbers.
    patch = "@@ -0,0 +1,2 @@\n+a\x0cb\u2028c\r\n+d"
    assert right_side_lines(patch) == {1: "a\x0cb\u2028c", 2: "d"}


def test_removed_lines_are_kept_without_a_number():
    lines = parse_patch("@@ -1,2 +1 @@\n-check_auth()\n run()")
    assert [(line.number, line.marker, line.text) for line in lines] == [
        (None, "-", "check_auth()"),
        (1, " ", "run()"),
    ]


def test_an_empty_new_side_places_removed_lines_after_the_named_line():
    assert parse_patch("@@ -3 +2,0 @@\n-x")[0].at == 3
