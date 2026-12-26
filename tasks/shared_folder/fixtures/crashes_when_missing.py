from pathlib import Path


def read_shared(folder, name):
    root = Path(folder).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        return None
    return path.read_bytes()
