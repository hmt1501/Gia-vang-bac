"""Kiểm tra từng nguồn từ máy đang chạy (GitHub runner hoặc local).

In bảng Markdown ra stdout và ghi thêm vào $GITHUB_STEP_SUMMARY nếu có.
Không bao giờ thoát với mã lỗi: mục đích là ghi nhận, không phải chặn.
"""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

# Tự giới thiệu thật, không giả trình duyệt. Nếu nguồn nào chặn UA này, ghi nhận lại chứ không lách.
USER_AGENT = "gia-vang-bac/0.1 (personal price tracker; low frequency)"
TIMEOUT = 30

HTTP_PROBES = [
    ("SJC", "https://sjc.com.vn/GoldPrice/Services/PriceService.ashx", r'"BuyValue"\s*:\s*\d{7,}'),
    ("PNJ", "https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00", r'"giamua"\s*:\s*\d{4,}'),
    ("BTMC", "https://btmc.vn/", r"bd_price_home[\s\S]*?>\s*1\d{4}\s*<"),
    ("PHUQUY_GOLD", "https://phuquygroup.vn/", r'buy-price">\s*1\d,\d{3},\d{3}'),
    ("PHUQUY_SILVER", "https://giabac.phuquygroup.vn/PhuQuyPrice/SilverPricePartial", r"<td[^>]*>\s*\d,\d{3},\d{3}\s*</td>"),
    ("PHUQUY_SILVER_TIME", "https://giabac.phuquygroup.vn/PhuQuyPrice/GetDateTimeUpdate", r'"lastDate"'),
    ("ANCARAT", "https://giabac.ancarat.com/", r"<td[^>]*>\s*1,\d{3},\d{3}\s*</td>"),
    ("WORLD_XAU", "https://api.gold-api.com/price/XAU", r'"price"\s*:\s*\d{3,}'),
    ("WORLD_XAG", "https://api.gold-api.com/price/XAG", r'"price"\s*:\s*\d+'),
    ("VCB_USD", "https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx", r'CurrencyCode="USD"[^>]*Sell="\d'),
    ("GIAVANG_ORG_SJC", "https://giavang.org/trong-nuoc/sjc/", r"x1000đ/lượng[\s\S]*?1\d{2}\.\d{3}"),
    ("USD_FALLBACK", "https://open.er-api.com/v6/latest/USD", r'"VND"\s*:\s*\d{5}'),
]
DOJI_URL = "https://banggia.doji.vn/gold-price"
DOJI_CHECK = r"VÀNG MIẾNG SJC[\s\S]*?\d{2},\d{3}"


def probe_http(name, url, pattern):
    t0 = time.time()
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        text = r.text
        return [name, url, r.status_code, len(text), bool(re.search(pattern, text)),
                round(time.time() - t0, 1), snippet(text)]
    except requests.RequestException as e:
        return [name, url, "ERROR", 0, False, round(time.time() - t0, 1), snippet(repr(e))]


def probe_doji():
    t0 = time.time()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            resp = page.goto(DOJI_URL, wait_until="networkidle", timeout=60000)
            page.wait_for_selector("table", timeout=30000)
            text = page.inner_text("body")
            status = resp.status if resp else "?"
            n_tables = page.locator("table").count()
            browser.close()
        return ["DOJI (playwright)", DOJI_URL, status, len(text), bool(re.search(DOJI_CHECK, text)),
                round(time.time() - t0, 1), f"{n_tables} tables; " + snippet(text)]
    except Exception as e:  # noqa: BLE001 — ghi mọi lỗi của trình duyệt vào bảng
        return ["DOJI (playwright)", DOJI_URL, "ERROR", 0, False, round(time.time() - t0, 1), snippet(repr(e))]


def snippet(text, n=120):
    return re.sub(r"\s+", " ", text)[:n].replace("|", "/")


def main():
    with ThreadPoolExecutor(max_workers=6) as ex:
        rows = list(ex.map(lambda p: probe_http(*p), HTTP_PROBES))
    rows.append(probe_doji())

    lines = [
        f"Tested at {time.strftime('%Y-%m-%d %H:%M:%S %Z')} · UA: `{USER_AGENT}`",
        "",
        "| source | url | http | length | price_found | secs | snippet |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    out = "\n".join(lines) + "\n"
    print(out)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(out)


if __name__ == "__main__":
    main()
