"""Giá thế giới XAU/XAG (gold-api.com, USD/oz) quy đổi theo tỷ giá bán USD của Vietcombank."""
import json
import re

from ..core import http_get, record
from ..units import parse_vn_number, usd_oz_to_vnd_luong

SOURCE = "WORLD"
XAU_URL = "https://api.gold-api.com/price/XAU"
XAG_URL = "https://api.gold-api.com/price/XAG"
VCB_URL = "https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx"


def fetch():
    return {"xau": http_get(XAU_URL), "xag": http_get(XAG_URL), "vcb": http_get(VCB_URL)}


def usd_vnd(vcb_xml):
    m = re.search(r'CurrencyCode="USD"[^>]*\bSell="([\d,.]+)"', vcb_xml)
    if not m:
        raise ValueError("Vietcombank: không thấy tỷ giá USD")
    return parse_vn_number(m.group(1))


def parse(raw, fetched_at=None):
    rate = usd_vnd(raw["vcb"])
    out = []
    for key, metal, name in (("xau", "gold", "XAU spot × VCB USD sell"),
                             ("xag", "silver", "XAG spot × VCB USD sell")):
        d = json.loads(raw[key])
        vnd = usd_oz_to_vnd_luong(float(d["price"]), rate)
        updated = (d.get("updatedAt") or "").replace("T", " ").replace("Z", " UTC")
        out.append(record(SOURCE, name, metal, vnd, vnd, updated, fetched_at))
    return out


def run():
    return parse(fetch())
