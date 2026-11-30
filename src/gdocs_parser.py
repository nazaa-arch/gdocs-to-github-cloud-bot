"""Fetch and parse daily repository ideas from a shared Google Doc."""

from dataclasses import dataclass
import re
from typing import List, Tuple
from urllib.request import Request, urlopen

UPDATE_HEADING_RE = re.compile(r"^#{1,3}\s*\*{0,2}Pembaruan:\s*(.+?)\*{0,2}\s*$", re.MULTILINE)


@dataclass
class RepoIdea:
    update_date: str
    title: str
    context: str


def fetch_google_doc_markdown(doc_id: str, timeout: int = 30) -> str:
    """Download a link-shared Google Doc as Markdown."""
    url = f"https://docs.google.com/document/d/{doc_id}/export?format=md"
    req = Request(url, headers={"User-Agent": "gdocs-to-github-cloud-bot/1.0"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def _clean_cell(cell: str) -> str:
    # Strip markdown links [text](url) -> text and excess whitespace/escapes
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
    text = text.replace("\\*", "*").replace("\\_", "_").replace("**", "")
    return re.sub(r"\s+", " ", text).strip()


def parse_latest_ideas(markdown_text: str) -> Tuple[str, List[RepoIdea]]:
    """Extract the latest '# Pembaruan:' section and its repository ideas table."""
    matches = list(UPDATE_HEADING_RE.finditer(markdown_text))
    if not matches:
        return ("unknown", [])

    # Take the first heading (newest at top) unless multiple exist with later dates;
    # documents typically prepend newest update at top or append at bottom.
    # Here we inspect the first heading; if it has a table, use it.
    target_match = matches[0]
    update_date = _clean_cell(target_match.group(1))
    start = target_match.end()
    end = matches[1].start() if len(matches) > 1 else len(markdown_text)
    section = markdown_text[start:end]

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

    return (update_date, ideas)
