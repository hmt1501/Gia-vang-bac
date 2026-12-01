"""Đọc/ghi Supabase qua REST API (PostgREST) bằng requests — không cần thư viện riêng."""
import os

import requests

TIMEOUT = 30


def _base():
    """Cần biến môi trường SUPABASE_URL (https://xxx.supabase.co) và SUPABASE_SECRET_KEY."""
    url, key = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_SECRET_KEY"]
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):  # key kiểu cũ (JWT service_role) cần thêm Authorization; key sb_secret_ thì không
        headers["Authorization"] = f"Bearer {key}"
    return f"{url}/rest/v1", headers


def _check(r):
    if not r.ok:
        raise RuntimeError(f"Supabase {r.request.method} {r.url} → HTTP {r.status_code}: {r.text[:300]}")
    return r


def select(table, **params):
    """params theo cú pháp PostgREST, vd order="fetched_at.asc", limit=1."""
    # ponytail: PostgREST trên Supabase trả tối đa 1000 dòng/lần; chỉ dùng cho bảng nhỏ hoặc truy vấn có limit
    base, headers = _base()
    return _check(requests.get(f"{base}/{table}", params={"select": "*", **params}, headers=headers,
                               timeout=TIMEOUT)).json()


def insert(table, rows, upsert=False):
    """Thêm dòng; upsert=True thì dòng trùng khóa chính được ghi đè."""
    if not rows:
        return
    base, headers = _base()
    prefer = "return=minimal" + (",resolution=merge-duplicates" if upsert else "")
    _check(requests.post(f"{base}/{table}", json=rows, headers={**headers, "Prefer": prefer}, timeout=TIMEOUT))
