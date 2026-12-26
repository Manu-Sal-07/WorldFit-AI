import os


def read_shared(folder, name):
    if ".." in name or os.path.isabs(name):
        return None
    path = os.path.join(folder, name)
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None
