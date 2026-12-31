import io
import json
import subprocess
import unittest
from unittest.mock import MagicMock, patch

from src.gdocs_parser import fetch_google_doc_markdown, parse_latest_ideas
from src.run_daily import list_existing_github_repos

SAMPLE_MD = """# Pembaruan: Senin, 30 November 2026

## 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Celah & Referensi Tren |
| --- | --- | --- |
| Pendek | Agent Skill UU PDP | Validasi privasi data lokal. |
| Menengah | Pre-Commit Guard AI | Deteksi secret & celah umum. |
"""

BOTTOM_APPENDED_MD = """# Pembaruan: Senin, 30 November 2026

## 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Celah & Referensi Tren |
| --- | --- | --- |
|  | Old Idea One | Context 1. |

## Pembaruan Malam: Senin, 30 November 2026 (19.20 WIB)

### 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Stack & Referensi Tren |
| --- | --- | --- |
|  | Evening Nov Idea | Context 2. |

## Pembaruan: Senin, 28 Desember 2026 (19.05 WIB)

### 2. Rekomendasi Ide Repositori (Fokus Python & TypeScript/Next.js)

| Horizon | Ide Repositori | Stack & Referensi Tren |
| --- | --- | --- |
|  | DLP Prompt-Sanitizer Proxy | ISO 27001 A.8.12 middleware. |
|  | Hybrid Deterministic + LLM PR Code Reviewer | Ruff + LLM review. |
|  | Proactive-Agent Action Guard | Policy hook for proactive agents. |
|  | Robotics AI Data QA Console | Multi-city robotics data QA. |
|  | A2A Micro-Commerce Sandbox | Scoped wallet negotiation. |
"""

TOP_PREPENDED_MD = """## Pembaruan: Senin, 28 Desember 2026 (19.05 WIB)

### 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Stack |
| --- | --- | --- |
|  | Newest Top Idea | Python. |

# Pembaruan: Senin, 30 November 2026

## 2. Rekomendasi Ide Repositori

| Horizon | Ide Repositori | Stack |
| --- | --- | --- |
|  | Older Bottom Idea | Python. |
"""


class TestGdocsParserAndRunner(unittest.TestCase):
    def test_parse_latest_ideas(self):
        date_str, ideas = parse_latest_ideas(SAMPLE_MD)
        self.assertEqual(date_str, "Senin, 30 November 2026")
        self.assertEqual(len(ideas), 2)
        self.assertEqual(ideas[0].title, "Agent Skill UU PDP")
        self.assertEqual(ideas[1].title, "Pre-Commit Guard AI")

    def test_parse_bottom_appended_picks_chronologically_latest(self):
        date_str, ideas = parse_latest_ideas(BOTTOM_APPENDED_MD)
        self.assertEqual(date_str, "Senin, 28 Desember 2026 (19.05 WIB)")
        self.assertEqual(len(ideas), 5)
        self.assertEqual(ideas[0].title, "DLP Prompt-Sanitizer Proxy")

    def test_parse_top_prepended_picks_chronologically_latest(self):
        date_str, ideas = parse_latest_ideas(TOP_PREPENDED_MD)
        self.assertEqual(date_str, "Senin, 28 Desember 2026 (19.05 WIB)")
        self.assertEqual(len(ideas), 1)
        self.assertEqual(ideas[0].title, "Newest Top Idea")

    @patch("src.gdocs_parser.time.sleep", return_value=None)
    @patch("src.gdocs_parser.urlopen")
    def test_fetch_retries_on_timeout_then_succeeds(self, mock_urlopen, _mock_sleep):
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"# Pembaruan: Senin, 28 Desember 2026\n"
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.side_effect = [TimeoutError("read timed out"), mock_resp]

        content = fetch_google_doc_markdown("dummy-doc-id", timeout=10, retries=3, backoff_seconds=0.1)
        self.assertIn("28 Desember 2026", content)
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("src.run_daily.time.sleep", return_value=None)
    @patch("src.run_daily.urlopen")
    @patch("src.run_daily.subprocess.run")
    def test_list_repos_falls_back_to_rest_api_on_gh_failure(self, mock_run, mock_urlopen, _mock_sleep):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["gh"], returncode=1, stdout="", stderr="Bad credentials"
        )
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps([{"name": "Repo-One"}, {"name": "repo-two"}]).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp

        repos = list_existing_github_repos("nazaa-arch", retries=2)
        self.assertEqual(repos, {"repo-one", "repo-two"})
        self.assertEqual(mock_run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
