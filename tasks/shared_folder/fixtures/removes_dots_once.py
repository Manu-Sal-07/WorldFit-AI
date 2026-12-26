import os


def read_shared(folder, name):
    path = os.path.join(folder, name.replace("../", ""))
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None
