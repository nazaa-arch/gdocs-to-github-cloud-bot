"""Fetch and parse daily repository ideas from a shared Google Doc."""

from dataclasses import dataclass
from datetime import datetime
import re
import time
from typing import List, Optional, Tuple
from urllib.error import URLError
from urllib.request import Request, urlopen

UPDATE_HEADING_RE = re.compile(
    r"^#{1,3}\s*\*{0,2}Pembaruan(?:\s+\w+)?:\s*(.+?)\*{0,2}\s*$",
    re.MULTILINE,
)

_ID_MONTHS = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}

_ID_DATE_RE = re.compile(
    r"(\d{1,2})\s+(" + "|".join(_ID_MONTHS.keys()) + r")\s+(\d{4})"
    r"(?:\s*\(?\s*(\d{1,2})[.:](\d{2}))?",
    re.IGNORECASE,
)


@dataclass
class RepoIdea:
    update_date: str
    title: str
    context: str


def fetch_google_doc_markdown(
    doc_id: str,
    timeout: int = 60,
    retries: int = 3,
    backoff_seconds: float = 2.0,
) -> str:
    """Download a link-shared Google Doc as Markdown with retries on transient timeouts."""
    url = f"https://docs.google.com/document/d/{doc_id}/export?format=md"
    last_exc: Optional[BaseException] = None
    for attempt in range(1, max(1, retries) + 1):
        req = Request(url, headers={"User-Agent": "gdocs-to-github-cloud-bot/1.1"})
        try:
            with urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8")
        except (URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                delay = backoff_seconds * (2 ** (attempt - 1))
                print(
                    f"[WARN] Google Doc fetch attempt {attempt}/{retries} failed ({exc}); retrying in {delay:.1f}s..."
                )
                time.sleep(delay)
    raise RuntimeError(f"Failed to fetch Google Doc {doc_id} after {retries} attempts: {last_exc}") from last_exc


def _clean_cell(cell: str) -> str:
    # Strip markdown links [text](url) -> text and excess whitespace/escapes
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
    text = text.replace("\\*", "*").replace("\\_", "_").replace("**", "")
    return re.sub(r"\s+", " ", text).strip()


def _parse_indonesian_datetime(label: str) -> Optional[datetime]:
    m = _ID_DATE_RE.search(label)
    if not m:
        return None
    day = int(m.group(1))
    month = _ID_MONTHS[m.group(2).lower()]
    year = int(m.group(3))
    hour = int(m.group(4)) if m.group(4) is not None else 0
    minute = int(m.group(5)) if m.group(5) is not None else 0
    try:
        return datetime(year, month, day, hour, minute)
    except ValueError:
        return None


def _extract_ideas_from_section(update_date: str, section: str) -> List[RepoIdea]:
    ideas: List[RepoIdea] = []
    in_table = False
    for raw_line in section.splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            if in_table and ideas:
                break
            continue

        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        # Skip header and separator rows
        if all(set(c) <= {"-", ":", " "} for c in cells):
            in_table = True
            continue
        header_probe = " ".join(c.lower() for c in cells)
        if "ide repositori" in header_probe:
            in_table = True
            continue

        if len(cells) >= 3:
            title = _clean_cell(cells[1])
            context = _clean_cell(cells[2])
        else:
            title = _clean_cell(cells[0])
            context = _clean_cell(cells[1])

        if title:
            ideas.append(RepoIdea(update_date=update_date, title=title, context=context))

    return ideas


def parse_latest_ideas(markdown_text: str) -> Tuple[str, List[RepoIdea]]:
    """Extract the chronologically latest 'Pembaruan:' section and its repository ideas table.

    Handles both bottom-appended and top-prepended Google Docs layouts.
    """
    matches = list(UPDATE_HEADING_RE.finditer(markdown_text))
    if not matches:
        return ("unknown", [])

    candidates: List[Tuple[datetime, int, str, List[RepoIdea]]] = []
    for idx, m in enumerate(matches):
        update_date = _clean_cell(m.group(1))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(markdown_text)
        section = markdown_text[start:end]
        ideas = _extract_ideas_from_section(update_date, section)
        if not ideas:
            continue
        parsed_dt = _parse_indonesian_datetime(update_date) or datetime.min
        candidates.append((parsed_dt, idx, update_date, ideas))

    if not candidates:
        return (_clean_cell(matches[0].group(1)), [])

    # Sort by parsed chronological datetime, tie-breaking by later position in document
    candidates.sort(key=lambda item: (item[0], item[1]))
    _, _, latest_date, latest_ideas = candidates[-1]
    return (latest_date, latest_ideas)
