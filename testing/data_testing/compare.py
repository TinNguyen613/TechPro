"""Full comparison of expected and actual results."""


class AppMismatch(AssertionError):
    """The shop returned something else than the reference: an application error."""


class DatasetError(Exception):
    """The test data itself is wrong, so nothing can be concluded about the shop."""


def compare(label, expected, actual, *, key=lambda row: row, order=None):
    """Check count, uniqueness, membership, content and order of every row.

    `order` replaces the exact order check with "this key never decreases", for
    sorts whose ties have no agreed order.
    """
    problems = []
    if len(expected) != len(actual):
        problems.append(f"số lượng: mong đợi {len(expected)}, thực tế {len(actual)}")
    expected_by_key = {key(row): row for row in expected}
    actual_by_key = {}
    duplicates = []
    for row in actual:
        if key(row) in actual_by_key:
            duplicates.append(key(row))
        actual_by_key[key(row)] = row
    missing = [k for k in expected_by_key if k not in actual_by_key]
    extra = [k for k in actual_by_key if k not in expected_by_key]
    changed = [
        f"{expected_by_key[k]} -> {row}"
        for k, row in actual_by_key.items()
        if k in expected_by_key and expected_by_key[k] != row
    ]
    for title, found in [
        ("trùng", duplicates),
        ("thiếu", missing),
        ("thừa", extra),
        ("sai nội dung", changed),
    ]:
        if found:
            problems.append(f"{title} {len(found)}: {', '.join(map(str, found[:3]))}")
    if not problems:
        if order:
            keys = [order(row) for row in actual]
            wrong = next((i for i in range(1, len(keys)) if keys[i] < keys[i - 1]), None)
        else:
            pairs = zip(expected, actual)
            wrong = next((i for i, (e, a) in enumerate(pairs) if e != a), None)
        if wrong is not None:
            before = f"{actual[wrong - 1]} rồi " if wrong else ""
            problems.append(f"sai thứ tự từ vị trí {wrong + 1}: {before}{actual[wrong]}")
    if problems:
        raise AppMismatch(f"{label}: " + "; ".join(problems))
    return len(actual)
