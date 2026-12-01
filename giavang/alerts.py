"""Cảnh báo bằng cách mở GitHub Issue trong repo — GitHub tự email cho chủ repo, không cần mật khẩu email."""
import os

import requests


def send(subject, lines):
    """Trong GitHub Actions cần GITHUB_TOKEN (quyền issues: write) và GITHUB_REPOSITORY. Thiếu → chỉ in ra log."""
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    body = "\n".join(f"- {line}" for line in lines)
    print(f"[alert] {subject}\n{body}")
    if not (token and repo):
        return
    r = requests.post(f"https://api.github.com/repos/{repo}/issues",
                      headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                      json={"title": f"[Giá vàng bạc] {subject}", "body": body}, timeout=30)
    r.raise_for_status()
