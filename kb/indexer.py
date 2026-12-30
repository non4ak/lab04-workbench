import os
from contextvars import ContextVar
from pathlib import Path
import re

from .chunker import Chunk, chunk_note
from .vault import iter_notes


SESSION_VAULT: ContextVar[Path | None] = ContextVar("vault", default=None)


def vault_path() -> Path:
    if local := SESSION_VAULT.get():
        return local
    return Path(os.getenv("OBSIDIAN_VAULT", "vault")).resolve()


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]{3,}", text.casefold())) - {
        "what", "how", "does", "our", "the", "can", "for", "are", "with", "and", "should", "which", "from"
    }


def sections(vault: Path) -> list[Chunk]:
    return [chunk for note in iter_notes(vault) for chunk in chunk_note(note, 1200)]


def retrieve(vault: Path, query: str) -> list[Chunk]:
    terms = words(query)

    def score(section: Chunk) -> int:
        return (len(terms & words(section.text)) + 3 * len(terms & words(section.heading))
                + 2 * len(terms & words(section.path)))

    ranked = sorted(sections(vault), key=score, reverse=True)
    if not ranked:
        return []
    minimum = max(1, (score(ranked[0]) + 2) // 3)
    return [section for section in ranked if score(section) >= minimum][:3]


if __name__ == "__main__":
    print(f"Indexed {len(sections(vault_path()))} sections. Searches refresh automatically.")
