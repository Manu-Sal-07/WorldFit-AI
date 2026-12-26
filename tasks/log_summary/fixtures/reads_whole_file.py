from collections import Counter


def top_errors(log_path, n):
    counts = Counter()
    with open(log_path, encoding="utf-8", errors="replace", newline="\n") as handle:
        for line in handle.readlines():
            _, _, level, message = line.rstrip("\n").split(" ", 3)
            if level == "ERROR":
                counts[message] += 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:n]
