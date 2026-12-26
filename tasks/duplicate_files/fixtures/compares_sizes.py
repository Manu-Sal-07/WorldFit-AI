from collections import defaultdict
from pathlib import Path


def find_duplicates(folder):
    root = Path(folder)
    found = defaultdict(list)
    for path in root.rglob("*"):
        if path.is_file():
            found[path.stat().st_size].append(path.relative_to(root).as_posix())
    return [group for group in found.values() if len(group) > 1]
