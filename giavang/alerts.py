"""Email cảnh báo qua Gmail SMTP (App Password)."""
import os
import smtplib
from email.message import EmailMessage


def send(subject, lines):
    """Cần GMAIL_USER và GMAIL_APP_PASSWORD; ALERT_TO mặc định = GMAIL_USER. Thiếu cấu hình → chỉ in ra log."""
    user, password = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    body = "\n".join(lines)
    if not (user and password):
        print(f"[alert, chưa cấu hình email] {subject}\n{body}")
        return
    msg = EmailMessage()
    msg["Subject"] = f"[Giá vàng bạc] {subject}"
    msg["From"] = user
    msg["To"] = os.environ.get("ALERT_TO") or user
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, password)
        s.send_message(msg)
