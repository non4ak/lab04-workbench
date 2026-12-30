from pathlib import Path
from urllib.parse import urlencode

from kb.chunker import Chunk


def link(vault: Path, path: str) -> str:
    return "obsidian://open?" + urlencode({"vault": vault.name, "file": path}, safe="/").replace("+", "%20")


def references(notes: list[Chunk]) -> list[str]:
    return list(dict.fromkeys(note.path for note in notes))
