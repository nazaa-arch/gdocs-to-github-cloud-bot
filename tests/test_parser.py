import unittest

from src.gdocs_parser import parse_latest_ideas

SAMPLE_MD = """# Pembaruan: Senin, 30 November 2026

## 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Celah & Referensi Tren |
| --- | --- | --- |
| Pendek | Agent Skill UU PDP | Validasi privasi data lokal. |
| Menengah | Pre-Commit Guard AI | Deteksi secret & celah umum. |
"""


class TestGdocsParser(unittest.TestCase):
    def test_parse_latest_ideas(self):
        date_str, ideas = parse_latest_ideas(SAMPLE_MD)
        self.assertEqual(date_str, "Senin, 30 November 2026")
        self.assertEqual(len(ideas), 2)
        self.assertEqual(ideas[0].title, "Agent Skill UU PDP")
        self.assertEqual(ideas[1].title, "Pre-Commit Guard AI")


if __name__ == "__main__":
    unittest.main()
