from collections import Counter


def top_errors(log_path, n):
    counts = Counter()
    with open(log_path, encoding="utf-8", errors="replace", newline="\n") as handle:
        for line in handle:
            if "ERROR " in line:
                counts[line.rstrip("\n").split("ERROR ", 1)[1]] += 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:n]
