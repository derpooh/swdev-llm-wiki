"""Markdown constructs shared by the catalog and journal checks."""
import re
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote


class Link(NamedTuple):
    destination: str
    wiki: bool
    entry: bool


FENCE = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})(.*)$")
CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
COMMENT_OR_CODE = re.compile(CODE.pattern + r"|<!--.*?(?:-->|$)")
WIKILINK = re.compile(r"(?<!\\)\[\[([^\]]+)\]\]")
LABEL = r"\[(?:\\.|[^\[\]\\]|\[[^\]]*\])*\]"
# Bare destinations may contain balanced parentheses. Angle brackets allow spaces.
BARE = r"(?:\\.|[^\s()<>\\]|\((?:\\.|[^\s()\\]|\([^()\s]*\))*\))+"
DEST = rf"(?:<(?P<angle>[^>]+)>|(?P<bare>{BARE}))"
TITLE = r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?"""
INLINE = re.compile(rf"(?<!\\)(?P<image>!)?{LABEL}\(\s*{DEST}{TITLE}\s*\)")
# A reference label cannot contain unescaped brackets, so `[[page]]: text` stays a wikilink.
DEFINITION = re.compile(rf"^\s*\[(?:\\.|[^\[\]\\])+\]:\s*{DEST}")
ROW_PREFIX = re.compile(r"\s*(?:\|\s*|[-*+]\s+|\d+[.)]\s+)?")
REMOTE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.\-]*:|//)")


def prose_lines(text, source):
    """Yield visible line numbers and text, skipping fenced examples."""
    marker = ""
    in_comment = False
    for number, line in enumerate(text.splitlines(), 1):
        if in_comment:
            end = line.find("-->")
            if end < 0:
                continue
            line = " " * (end + 3) + line[end + 3:]
            in_comment = False
        fence = FENCE.match(line)
        if marker:
            if fence and fence[1].startswith(marker) and not fence[2].strip():
                marker = ""
        elif fence and not (fence[1][0] == "`" and "`" in fence[2]):
            marker, opening = fence[1], number
        else:
            if "<!--" in line:
                for match in COMMENT_OR_CODE.finditer(line):
                    if match[0].startswith("<!--"):
                        in_comment = not match[0].endswith("-->")
                        line = line[:match.start()] + " " * len(match[0]) + line[match.end():]
            yield number, line
    if marker:
        raise ValueError(f"{source}:{opening}: unclosed code fence")


def links(line):
    line = CODE.sub(lambda span: " " * len(span[0]), line)
    for match in WIKILINK.finditer(line):
        yield Link(re.split(r"\\?\|", match[1], maxsplit=1)[0].strip(), True, False)
    for match in INLINE.finditer(line):
        entry = not match["image"] and ROW_PREFIX.fullmatch(line[:match.start()]) is not None
        yield Link(match["angle"] or match["bare"], False, entry)
    definition = DEFINITION.match(line)
    if definition:
        yield Link(definition["angle"] or definition["bare"], False, False)


def local_path(raw):
    path = unquote(re.split(r"[?#]", raw, maxsplit=1)[0])
    return re.sub(r"\\([^\w\s])", r"\1", path)


def target_for(link, source, root):
    raw = link.destination
    if REMOTE.match(raw) or raw.startswith(("#", "?")):
        return None
    path = local_path(raw)
    if not path:
        return None
    if link.wiki and not path.endswith(".md"):
        path += ".md"
    return ((root if link.wiki else source.parent) / Path(path)).resolve()
