from pathlib import Path


def read_shared(folder, name):
    root = Path(folder).resolve()
    try:
        path = (root / name).resolve()
        if path.is_relative_to(root) and path.is_file():
            return path.read_bytes()
    except (OSError, ValueError):
        pass
    return None
