"""Lyrics validation and formatting for Synbai Music Studio.

Validates lyrics text before sending it to the ACE-Step engine: length limits,
structure tags, and language hints. Does not modify the generation semantics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

MAX_LYRICS_CHARS = 4096
MAX_CAPTION_CHARS = 512
INSTRUMENTAL_TAG = "[Instrumental]"

SECTION_TAGS = frozenset({
    "[Verse]", "[Chorus]", "[Bridge]", "[Intro]", "[Outro]",
    "[Pre-Chorus]", "[Hook]", "[Interlude]", "[Refrain]",
    "[Break]", "[Drop]", "[Instrumental]",
})

_SECTION_RE = re.compile(r"\[([A-Za-z][A-Za-z0-9 _-]{0,30})\]")


@dataclass
class LyricsReport:
    """Result of lyrics validation."""

    valid: bool
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    sections_found: List[str] = field(default_factory=list)
    char_count: int = 0
    is_instrumental: bool = False


def validate_lyrics(text: str) -> LyricsReport:
    """Validate lyrics text and return a structured report.

    Does not reject unknown section tags — the engine handles them — but warns.
    """
    report = LyricsReport(valid=True, char_count=len(text))
    stripped = text.strip()

    if not stripped:
        report.is_instrumental = True
        return report

    if stripped == INSTRUMENTAL_TAG:
        report.is_instrumental = True
        report.sections_found = [INSTRUMENTAL_TAG]
        return report

    if len(text) > MAX_LYRICS_CHARS:
        report.errors.append(
            f"Lyrics exceed {MAX_LYRICS_CHARS} characters ({len(text)})."
        )
        report.valid = False

    sections = _SECTION_RE.findall(text)
    report.sections_found = [f"[{s}]" for s in sections]

    unknown = [tag for tag in report.sections_found if tag not in SECTION_TAGS]
    if unknown:
        report.warnings.append(f"Unknown section tags: {', '.join(unknown)}.")

    if report.sections_found and INSTRUMENTAL_TAG in report.sections_found:
        non_inst = [s for s in report.sections_found if s != INSTRUMENTAL_TAG]
        if non_inst:
            report.warnings.append(
                "[Instrumental] mixed with vocal sections — engine may ignore lyrics."
            )

    return report


def validate_caption(text: str) -> Optional[str]:
    """Return an error message if the caption is invalid, else None."""
    if len(text) > MAX_CAPTION_CHARS:
        return f"Caption exceeds {MAX_CAPTION_CHARS} characters ({len(text)})."
    return None


def format_for_engine(lyrics: str, instrumental: bool = False) -> str:
    """Prepare lyrics text for the ACE-Step engine.

    Returns ``[Instrumental]`` when instrumental mode is selected or lyrics
    are empty. Otherwise returns the text as-is (the engine handles formatting).
    """
    if instrumental or not lyrics.strip():
        return INSTRUMENTAL_TAG
    return lyrics.strip()
