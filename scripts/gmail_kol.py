"""Doc newsletter KOL tu Gmail (IMAP, app password) -> dung cho bai Substack tra phi va tim KOL moi.

Cau hinh trong .env (git-ignored): GMAIL_USER, GMAIL_SECRET_FILE (file chua app password). KHONG in secret.
Dung:
    python scripts/gmail_kol.py senders [--since 01-Jun-2026]            # thong ke nguoi gui newsletter
    python scripts/gmail_kol.py fetch --kol linh-phan --from freelancetofreedom [--since 01-Jun-2026]
fetch ghi kols/<slug>/raw/gmail.jsonl (incremental theo Message-ID).
"""
import argparse, collections, email, html, imaplib, json, os, re
from email.header import decode_header, make_header
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def env(name):
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return os.environ.get(name, "")


USER = env("GMAIL_USER")


def password():
    # file secret co dong <localpart>_app_pass="xxxx xxxx xxxx xxxx"
    key = USER.split("@")[0] + "_app_pass"
    m = re.search(key + r'\s*=\s*"?([^"\n]+)"?', Path(env("GMAIL_SECRET_FILE")).read_text(encoding="utf-8"))
    return m.group(1).replace(" ", "")


def conn():
    M = imaplib.IMAP4_SSL("imap.gmail.com")
    M.login(USER, password())
    M.select('"[Gmail]/All Mail"', readonly=True)
    return M


def hdr(v):
    return str(make_header(decode_header(v or "")))


def body_text(msg):
    parts = [p for p in msg.walk() if p.get_content_type() in ("text/html", "text/plain")]
    htmlp = next((p for p in parts if p.get_content_type() == "text/html"), None)
    p = htmlp or (parts[0] if parts else None)
    if not p:
        return ""
    raw = p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8", "ignore")
    if htmlp:
        raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S)
        raw = re.sub(r"</(p|h\d|li|div|tr|blockquote)>|<br\s*/?>", "\n", raw)
        raw = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return "\n".join(re.sub(r"[ \t\xa0\u200c\u034f]+", " ", l).strip() for l in raw.splitlines() if l.strip())


def senders(a):
    M = conn()
    _, d = M.search(None, f'(SINCE {a.since} OR OR FROM "substack.com" HEADER List-Unsubscribe "" FROM "newsletter")')
    ids = d[0].split()
    c = collections.Counter()
    for i in range(0, len(ids), 200):
        _, data = M.fetch(b",".join(ids[i:i + 200]), "(BODY.PEEK[HEADER.FIELDS (FROM)])")
        for item in data:
            if isinstance(item, tuple):
                c[hdr(email.message_from_bytes(item[1]).get("From"))] += 1
    for k, v in c.most_common(a.top):
        print(v, k)


def fetch(a):
    M = conn()
    out = ROOT / "kols" / a.kol / "raw" / "gmail.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = {json.loads(l)["message_id"] for l in out.read_text(encoding="utf-8").splitlines() if l.strip()} if out.exists() else set()
    _, d = M.search(None, f'(SINCE {a.since} FROM "{a.sender}")')
    new = 0
    with out.open("a", encoding="utf-8") as fh:
        for mid in d[0].split():
            _, data = M.fetch(mid, "(RFC822)")
            msg = email.message_from_bytes(data[0][1])
            key = msg.get("Message-ID", mid.decode())
            if key in seen:
                continue
            link = re.search(r"https://[^\s\"'<>]+/p/[a-z0-9\-]+", msg.as_string())
            rec = {"source": "gmail", "message_id": key, "date": email.utils.parsedate_to_datetime(msg["Date"]).strftime("%Y-%m-%d"),
                   "from": hdr(msg["From"]), "title": hdr(msg["Subject"]), "url": link.group(0) if link else "", "text": body_text(msg)}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            new += 1
    print(f"{a.kol}: +{new} mail -> {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["senders", "fetch"])
    ap.add_argument("--since", default="01-Jun-2026")
    ap.add_argument("--kol")
    ap.add_argument("--from", dest="sender")
    ap.add_argument("--top", type=int, default=60)
    a = ap.parse_args()
    senders(a) if a.what == "senders" else fetch(a)


if __name__ == "__main__":
    main()
