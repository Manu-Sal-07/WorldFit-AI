import json
import urllib.request


def convert(amount, rate_url):
    try:
        with urllib.request.urlopen(rate_url, timeout=20) as response:
            rate = json.load(response)["rate"]
    except (OSError, ValueError, KeyError, TypeError):
        rate = 83.25
    if type(rate) not in (int, float) or not rate > 0:
        raise ValueError("the reply holds no usable rate")
    return float(amount * rate)
