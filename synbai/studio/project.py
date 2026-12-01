"""Album project data model and deterministic JSON persistence."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

@dataclass
class Track:
    """One album track and its generated media references."""
    title: str
    lyrics: str = ""
    prompt: str = ""
    audio_path: str | None = None
    cover_path: str | None = None
    video_path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass
class AlbumProject:
    """Portable album project containing tracks and shared visual identity."""
    title: str
    artist: str = ""
    genre: str = ""
    visual_prompt: str = ""
    cover_path: str | None = None
    tracks: list[Track] = field(default_factory=list)

    def add_track(self, title: str, **kwargs: Any) -> Track:
        """Append and return a track with a non-empty title."""
        if not title.strip():
            raise ValueError("Track title cannot be empty")
        track = Track(title=title.strip(), **kwargs)
        self.tracks.append(track)
        return track

    def save(self, path: str | Path) -> Path:
        """Persist project JSON and return its resolved path."""
        target = Path(path).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "AlbumProject":
        """Load a project JSON file and validate its track structure."""
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
        tracks = [Track(**item) for item in data.pop("tracks", [])]
        return cls(tracks=tracks, **data)
