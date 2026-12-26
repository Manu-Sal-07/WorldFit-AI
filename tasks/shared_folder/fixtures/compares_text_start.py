import os


def read_shared(folder, name):
    path = os.path.abspath(os.path.join(folder, name))
    if not path.startswith(os.path.abspath(folder)):
        return None
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None
