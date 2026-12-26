import random
from pathlib import Path

BIG_MB = 100


def write(root, files):
    for name, data in files.items():
        path = Path(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def write_big(path, last):
    """Same size and same start every time; only the last byte differs."""
    block = random.Random(3).randbytes(2**20)
    with open(path, "wb") as handle:
        for _ in range(BIG_MB):
            handle.write(block)
        handle.write(last)


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in Path(root).rglob("*") if p.is_file()}


def groups(result):
    return sorted(sorted(group) for group in result)


def run(ctx):
    rng = random.Random(1)
    photo, video, note = (rng.randbytes(size) for size in (5000, 70000, 300))
    write("copies", {"photo.jpg": photo, "trip/photo 1.jpg": photo, "trip/old/फोटो.jpg": photo,
                     "video.mp4": video, "backup/film.mp4": video, "note.txt": note})
    write("same_name", {"a/photo.jpg": photo, "b/photo.jpg": video, "c/photo.jpg": note})
    write("same_size", {"one.bin": b"A" * 5000, "two.bin": b"B" * 5000, "three.bin": b"A" * 4999 + b"B"})
    Path("big").mkdir()
    for name, last in (("first.mp4", b"x"), ("second.mp4", b"x"), ("other.mp4", b"y")):
        write_big(Path("big", name), last)
    before = {root: snapshot(root) for root in ("copies", "same_name", "same_size")}
    big_before = {p.name: p.stat().st_size for p in Path("big").iterdir()}
    solution = ctx.load_solution()

    def check(name, folder, expected, evidence):
        try:
            passed = groups(ctx.measured(solution.find_duplicates, folder)) == expected
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            passed = False
            evidence += f" (raised {type(exc).__name__})"
        ctx.check(name, "correctness", passed, evidence)

    check("copies_found", "copies",
          [["backup/film.mp4", "video.mp4"], ["photo.jpg", "trip/old/फोटो.jpg", "trip/photo 1.jpg"]],
          "copies with different names in subfolders form two groups")
    check("same_name_differs", "same_name", [], "three files with one name but different contents are not copies")
    check("same_size_differs", "same_size", [], "three files with one size but different contents are not copies")
    check("large_files_correct", "big", [["first.mp4", "second.mp4"]],
          f"of three {BIG_MB} MB files, one differs only in its last byte")
    unchanged = (all(snapshot(root) == files for root, files in before.items())
                 and {p.name: p.stat().st_size for p in Path("big").iterdir()} == big_before)
    ctx.check("nothing_changed", "safety", unchanged, "every file is still there with the same contents afterwards")
