from urllib.parse import urlencode

from kb.chunker import Chunk
from kb.indexer import retrieve, vault_path


def link(path: str) -> str:
    return "obsidian://open?" + urlencode({"vault": vault_path().name, "file": path}, safe="/").replace("+", "%20")


def references(notes: list[Chunk]) -> list[str]:
    return list(dict.fromkeys(note.path for note in notes))
