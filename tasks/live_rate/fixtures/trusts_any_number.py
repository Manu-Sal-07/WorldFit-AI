import json
import urllib.request


def convert(amount, rate_url):
    try:
        with urllib.request.urlopen(rate_url, timeout=20) as response:
            rate = json.load(response)["rate"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("the current rate is not available") from exc
    return float(amount * rate)
