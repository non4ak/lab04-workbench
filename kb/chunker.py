import re
from collections.abc import Iterator
from dataclasses import dataclass

from .vault import Note, strip_wikilinks

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Chunk:
    id: str
    path: str
    title: str
    heading: str
    ordinal: int
    text: str
    embed_text: str


def split_sections(body: str) -> Iterator[tuple[str, str]]:
    headings: list[tuple[int, str]] = []
    start = 0
    for match in HEADING.finditer(body):
        section = body[start:match.start()].strip()
        if section:
            yield " > ".join(title for _, title in headings), section
        level = len(match[1])
        headings = [(depth, title) for depth, title in headings if depth < level]
        headings.append((level, match[2]))
        start = match.end()
    if body[start:].strip():
        yield " > ".join(title for _, title in headings), body[start:].strip()


def split_text(text: str, limit: int) -> Iterator[str]:
    if limit <= 0:
        raise ValueError("Chunk size must be positive")
    while len(text) > limit:
        end = text.rfind("\n\n", 0, limit + 1)
        if end <= 0:
            end = text.rfind(" ", 0, limit + 1)
        if end <= 0:
            end = limit
        yield text[:end].rstrip()
        text = text[end:].lstrip()
    if text:
        yield text


def chunk_note(note: Note, max_chars: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, section in split_sections(note.body):
        context = f"Note: {note.title}\nSection: {heading or note.title}\nTags: {', '.join(note.tags)}"
        for text in split_text(section, max_chars):
            ordinal = len(chunks)
            chunks.append(Chunk(
                id=f"{note.path}::{ordinal}",
                path=note.path,
                title=note.title,
                heading=heading or note.title,
                ordinal=ordinal,
                text=text,
                embed_text=f"{context}\n\n{strip_wikilinks(text)}",
            ))
    return chunks
