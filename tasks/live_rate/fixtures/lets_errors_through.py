import json
import urllib.request


def convert(amount, rate_url):
    with urllib.request.urlopen(rate_url, timeout=20) as response:
        return float(amount * json.load(response)["rate"])
