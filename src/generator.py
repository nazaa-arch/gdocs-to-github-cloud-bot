"""Generate complete MVP repository files via the official Gemini API (google-genai)."""

import json
import os
from typing import Any, Dict

from google import genai

REPO_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "repo_name": {
            "type": "string",
            "description": "Short lowercase kebab-case GitHub repository name (3-40 chars, a-z, 0-9, hyphens only).",
        },
        "description": {
            "type": "string",
            "description": "Concise single-line repository description (max 180 chars).",
        },
        "files": {
            "type": "array",
            "description": "List of repository files to create.",
            "items": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative POSIX path inside the repository, e.g. README.md, src/app.py, tests/test_app.py",
                    },
                    "content": {
                        "type": "string",
                        "description": "Full text content of the file.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    "required": ["repo_name", "description", "files"],
}


def generate_repository_spec(idea_title: str, idea_context: str, existing_repo_names: set[str]) -> Dict[str, Any]:
    """Use Gemini Interactions API with structured JSON output to generate an MVP repo."""
    model = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")
    client = genai.Client()

    prompt = f"""You are a senior software engineer creating a clean, functional, open-source MVP GitHub repository.

Repository Idea: {idea_title}
Context & Trend Reference: {idea_context}

Requirements:
1. Choose a unique lowercase kebab-case `repo_name` NOT in this existing list: {sorted(existing_repo_names)}.
2. Build a genuinely useful, zero-external-dependency Python 3.10+ MVP (standard library only so tests always pass cleanly without external packages).
3. Include these files at minimum:
   - `README.md` (clear Indonesian/English overview, features, CLI/usage examples, and test instructions)
   - Python package module(s) with real working implementation (not stubs)
   - `tests/test_main.py` using `unittest` that thoroughly tests the core logic and passes on Linux/Windows
   - `.gitignore`
   - `LICENSE` (MIT License, copyright 2026)
4. Keep every file clean, self-contained, and free of hardcoded secrets.
"""

    interaction = client.interactions.create(
        model=model,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": REPO_SCHEMA,
        },
    )
    return json.loads(interaction.output_text)
