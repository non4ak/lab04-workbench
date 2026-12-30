import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

import frontmatter

WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
INLINE_TAG = re.compile(r"(?<!\S)#([\w/-]+)")


@dataclass(frozen=True)
class Note:
    path: str
    title: str
    body: str
    tags: tuple[str, ...]
    aliases: tuple[str, ...]
    links: tuple[str, ...]
    properties: dict[str, object]
    content_hash: str


def note_paths(vault: Path) -> Iterator[Path]:
    if not vault.is_dir():
        raise NotADirectoryError(vault)
    for path in sorted(vault.rglob("*.md")):
        if any(part.startswith((".", "_")) for part in path.relative_to(vault).parts):
            continue
        if path.is_file() and path.resolve().is_relative_to(vault.resolve()):
            yield path


def resolve_note_path(vault: Path, name: str) -> Path:
    relative = PureWindowsPath(name)
    if relative.anchor or not relative.parts or any(
        part.startswith((".", "_")) or ":" in part for part in relative.parts
    ):
        raise ValueError(f"Invalid vault path: {name!r}")
    target = relative.as_posix().removesuffix(".md") + ".md"
    matches = [
        path for path in note_paths(vault)
        if path.relative_to(vault).as_posix() == target or path.name == target
    ]
    if not matches:
        raise FileNotFoundError(f"No note named {name!r} in {vault}")
    if len(matches) > 1:
        raise ValueError(f"Use a folder-qualified path for {name!r}")
    return matches[0]


def names(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return tuple(value)
    raise ValueError(f"Expected a string or list of strings, received {value!r}")


def read_note(vault: Path, path: Path) -> Note:
    relative = path.resolve().relative_to(vault.resolve())
    if relative.suffix != ".md" or any(p.startswith((".", "_")) for p in relative.parts):
        raise ValueError(f"Expected a visible Markdown note: {relative}")
    raw = (vault.resolve() / relative).read_bytes()
    metadata, body = frontmatter.parse(raw.decode("utf-8-sig"))
    tags = names(metadata.get("tags")) + tuple(INLINE_TAG.findall(body))
    links = tuple(match[1] for match in WIKILINK.finditer(body))
    return Note(
        path=relative.as_posix(),
        title=relative.stem,
        body=body,
        tags=tuple(dict.fromkeys(tags)),
        aliases=names(metadata.get("aliases")),
        links=tuple(dict.fromkeys(links)),
        properties=metadata,
        content_hash=hashlib.sha256(raw).hexdigest(),
    )


def iter_notes(vault: Path) -> Iterator[Note]:
    for path in note_paths(vault):
        yield read_note(vault, path)


def strip_wikilinks(text: str) -> str:
    return WIKILINK.sub(lambda match: match[2] or match[1], text)
