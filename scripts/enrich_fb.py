"""Bo sung cho bai Facebook da crawl: comment (qua browser 9334) va transcript video (yt-dlp + faster-whisper local).

Dung:
    python scripts/enrich_fb.py comments --kol vu-minh-tra [--max 30] [--limit 500]
    python scripts/enrich_fb.py transcripts --kol vu-minh-tra [--model small] [--max-min 90]
Ket qua: kols/<slug>/raw/fb_comments.jsonl, kols/<slug>/raw/fb_transcripts.jsonl (incremental theo url).
Comment: dung lai fetch_facebook cua E:/content-factory/scripts/fetch_comments.py (da kiem chung voi Reel).
Transcript: model tai 1 lan; HF_HOME=E:/ai-models/hf. Audio tam xoa ngay sau khi doc.
"""
import argparse, json, os, random, subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import watchdog  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CF = Path("E:/content-factory/scripts")


def load(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def comments(a, posts, out):
    sys.path.insert(0, str(CF))
    import fetch_comments as fc
    from playwright.sync_api import sync_playwright
    done = {r["url"] for r in load(out)}
    todo = [p for p in posts if p["url"] not in done][: a.limit]
    print(f"comments: {len(todo)} bai can lay", flush=True)
    with sync_playwright() as pw, out.open("a", encoding="utf-8") as fh:
        b = pw.chromium.connect_over_cdp(fc.CDP)
        pg = b.contexts[0].new_page()
        try:
            for i, p in enumerate(todo, 1):
                watchdog.beat()
                try:
                    data = fc.fetch_facebook(pg, p["url"])
                except SystemExit:
                    print("FB doi dang nhap / bi chan -> dung"); break
                except Exception as e:
                    print("loi", p["url"][:70], str(e).split("\n")[0][:100]); continue
                if "/checkpoint/" in pg.url:
                    print("CHECKPOINT -> dung"); break
                rows = [r for r in data["comments"] if r.get("text")]
                tops = sorted([r for r in rows if not r.get("is_reply")], key=lambda r: -r.get("likes", 0))
                reps = [r for r in rows if r.get("is_reply")]
                rec = {"url": p["url"], "total_label": data.get("total_label"), "loaded": len(rows),
                       "top": tops[: a.max], "replies": reps[: a.max]}
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n"); fh.flush()
                print(f"[{i}/{len(todo)}] {len(rows)} cmt {p['url'][:70]}", flush=True)
                time.sleep(random.uniform(2, 4))
        finally:
            pg.close()


def duration(url):
    r = subprocess.run(["yt-dlp", "--no-update", "--print", "duration", url], capture_output=True, text=True, timeout=120)
    try:
        return float(r.stdout.strip().splitlines()[-1])
    except Exception:
        return None


def transcripts(a, posts, out):
    os.environ.setdefault("HF_HOME", "E:/ai-models/hf")
    from faster_whisper import WhisperModel
    done = {r["url"] for r in load(out)}
    todo = [p for p in posts if p.get("kind") in ("reel", "video", "live") or p.get("has_video")]
    todo = [p for p in todo if p["url"] not in done][: a.limit]
    print(f"transcripts: {len(todo)} video", flush=True)
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    watchdog.STALL_MIN = max(watchdog.STALL_MIN, 45)  # whisper 1 video dai co the lau
    with out.open("a", encoding="utf-8") as fh:
        for i, p in enumerate(todo, 1):
            watchdog.beat()
            dur = duration(p["url"])
            rec = {"url": p["url"], "duration_s": dur, "model": a.model}
            if dur is None:
                rec["error"] = "yt-dlp khong doc duoc video (co the khong phai video / can dang nhap)"
            elif dur > a.max_min * 60:
                rec["error"] = f"bo qua: dai {dur/60:.0f} phut > {a.max_min}"
            else:
                with tempfile.TemporaryDirectory() as td:
                    r = subprocess.run(["yt-dlp", "--no-update", "-f", "bestaudio/best", "-x", "--audio-format", "m4a",
                                        "-o", os.path.join(td, "a.%(ext)s"), p["url"]], capture_output=True, text=True, timeout=1800)
                    files = list(Path(td).glob("a.*"))
                    if not files:
                        rec["error"] = "tai audio loi: " + (r.stderr or "")[-200:]
                    else:
                        segs, info = model.transcribe(str(files[0]), language="vi", vad_filter=True)
                        rec["segments"] = [[round(s.start), s.text.strip()] for s in segs]
                        rec["text"] = " ".join(s[1] for s in rec["segments"])
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n"); fh.flush()
            print(f"[{i}/{len(todo)}] {rec.get('error') or str(len(rec.get('text', ''))) + 'c'} {p['url'][:70]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["comments", "transcripts"])
    ap.add_argument("--kol", required=True)
    ap.add_argument("--max", type=int, default=30, help="so comment goc / reply giu lai moi bai")
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--model", default="small")
    ap.add_argument("--max-min", type=float, default=90)
    a = ap.parse_args()
    watchdog.start()
    raw = ROOT / "kols" / a.kol / "raw"
    posts = load(raw / "facebook.jsonl")
    if a.what == "comments":
        comments(a, posts, raw / "fb_comments.jsonl")
    else:
        transcripts(a, posts, raw / "fb_transcripts.jsonl")


if __name__ == "__main__":
    main()
