from collections import Counter
from collections.abc import Iterable


def app_patterns(rows: Iterable[tuple[str, int]]) -> list[tuple[str, int]]:
    counts: Counter[str] = Counter()
    for app_name, count in rows:
        counts[app_name] += count
    return counts.most_common()
