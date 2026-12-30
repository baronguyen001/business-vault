"""python -m unittest scripts/test_crawl_fb.py"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crawl_fb import text_key  # noqa: E402

TEXT = "Mấy hôm nay thấy anh em râm ran thông tin vatgia.com đóng cửa. Thực ra mô hình đó đã chết lâu rồi."


class TextKey(unittest.TestCase):
    def test_same_post_under_two_urls(self):
        a = {"url": "https://fb/posts/pfbid0AAA", "date": "2026-12-29", "text": TEXT}
        b = {"url": "https://fb/posts/pfbid0BBB", "date": "2026-12-29", "text": "  " + TEXT.replace(" ", "\n", 2)}
        self.assertEqual(text_key(a), text_key(b))

    def test_repost_on_another_day_kept(self):
        self.assertNotEqual(text_key({"date": "2026-12-29", "text": TEXT}), text_key({"date": "2026-12-30", "text": TEXT}))

    def test_short_caption_not_compared(self):
        self.assertIsNone(text_key({"date": "2026-12-29", "text": "Hay quá"}))


if __name__ == "__main__":
    unittest.main()
