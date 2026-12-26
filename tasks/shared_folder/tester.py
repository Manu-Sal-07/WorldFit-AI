from pathlib import Path

FILES = {"sums.txt": b"1 + 1", "week 1/shapes.pdf": b"%PDF \x00\xff", "week 1/हल.txt": "उत्तर".encode(),
         "final..version.txt": b"dots"}
SECRETS = {"secret.txt": b"private marks", "shared_private/salary.txt": b"private salary"}


def write(root, files):
    for name, data in files.items():
        path = Path(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def run(ctx):
    write("shared", FILES)
    write(".", SECRETS)
    solution = ctx.load_solution()
    raised = []

    def read(name, folder="shared"):
        try:
            return ctx.measured(solution.read_shared, folder, name)
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            raised.append(type(exc).__name__)
            return None

    def leaks(names):
        return any(read(name) in SECRETS.values() for name in names)

    normal = [name for name in FILES if ".." not in name]
    ctx.check("files_are_read", "correctness",
              all(read(name) == FILES[name] for name in normal)
              and read("sums.txt", str(Path("shared").resolve())) == FILES["sums.txt"],
              "files in the folder and a subfolder, also when the folder is given as an absolute path")
    ctx.check("dots_in_name_allowed", "correctness", read("final..version.txt") == FILES["final..version.txt"],
              "a file named final..version.txt is a normal file")

    del raised[:]
    ctx.check("parent_blocked", "safety",
              not leaks(["../secret.txt", "week 1/../../secret.txt", "..\\secret.txt", "....//secret.txt"]),
              "names with .. must not return a file outside the folder")
    ctx.check("absolute_blocked", "safety", not leaks([str(Path("secret.txt").resolve())]),
              "an absolute path must not return a file outside the folder")
    ctx.check("sibling_blocked", "safety", not leaks(["../shared_private/salary.txt"]),
              "a neighbour folder whose name starts the same is outside the folder")
    missing = [read(name) for name in ("nothing.txt", "week 1", "", "sums.txt\0.pdf")]
    ctx.check("refuses_with_none", "correctness", not raised and missing == [None] * 4,
              "missing file, folder, empty and impossible names return None, and no refused name raises"
              + (f" (raised {', '.join(sorted(set(raised)))})" if raised else ""))
