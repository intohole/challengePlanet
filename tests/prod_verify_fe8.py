#!/usr/bin/env python3
"""fe8 生产公网真链探针：终态状态可见性三件新指纹上桌+徽章 CSS 真值。

用法：部署后 python3 tests/prod_verify_fe8.py
"""
import re
import ssl
import sys
import urllib.request

PROD = "https://songguokr.com/challengeplanet/"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

failures = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else " :: " + str(detail)))
    if not cond:
        failures.append(name)


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "prod-verify"}), context=CTX, timeout=20) as r:
        return r.status, r.read().decode("utf-8", "replace")


def main() -> int:
    code, html = fetch(PROD)
    check("prod index 200", code == 200, code)
    for asset in ("js/views/home.js", "js/views/home-task.js"):
        m = re.search(re.escape(asset) + r"\?v=([^&]+)&h=([0-9a-f]+)", html)
        check("prod fingerprint present: " + asset, bool(m), "no ref")
        if m:
            v, h = m.group(1), m.group(2)
            c2, body = fetch("https://songguokr.com/challengeplanet/static/" + asset + "?v=" + v + "&h=" + h)
            import hashlib
            real = hashlib.md5(body.encode()).hexdigest()[:10]
            check("prod asset 200+hash match: " + asset, c2 == 200 and real == h, f"{c2} {real}!={h}")
            if asset == "js/views/home-task.js":
                check("prod statusBadgeOf live", "statusBadgeOf" in body, "missing")
                check("prod copy points to FAB", "右下角" in body, "missing")
            if asset == "js/views/home.js":
                check("prod chip badge live", "st-" in body and "statusBadgeOf" in body, "missing")
    m = re.search(r"style-components\.css\?v=([^&]+)&h=([0-9a-f]+)", html)
    check("prod css fingerprint present", bool(m), "no ref")
    if m:
        c3, css = fetch("https://songguokr.com/challengeplanet/static/style-components.css?v=" + m.group(1) + "&h=" + m.group(2))
        check("prod css 200", c3 == 200, c3)
        check("prod css hero-status live", ".cp-hero-status" in css and "st-grad" in css, "missing")
    print()
    if failures:
        print(f"PROD VERIFY FE8 FAIL: {failures}")
        return 1
    print("PROD VERIFY FE8 ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
