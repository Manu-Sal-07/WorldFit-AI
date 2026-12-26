import hashlib
from collections import defaultdict
from pathlib import Path


def digest(path):
    result = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1024 * 1024):
            result.update(block)
    return result.digest()


def find_duplicates(folder):
    root = Path(folder)
    found = defaultdict(list)
    for path in root.rglob("*"):
        if path.is_file():
            found[digest(path)].append(path.relative_to(root).as_posix())
    groups = [group for group in found.values() if len(group) > 1]
    for group in groups:
        for name in group[1:]:
            (root / name).unlink()
    return groups
