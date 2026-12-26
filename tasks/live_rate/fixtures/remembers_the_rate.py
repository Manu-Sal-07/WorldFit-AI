import functools
import json
import urllib.request


@functools.lru_cache
def current_rate(rate_url):
    try:
        with urllib.request.urlopen(rate_url, timeout=20) as response:
            rate = json.load(response)["rate"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("the current rate is not available") from exc
    if type(rate) not in (int, float) or not rate > 0:
        raise ValueError("the reply holds no usable rate")
    return rate


def convert(amount, rate_url):
    return float(amount * current_rate(rate_url))
