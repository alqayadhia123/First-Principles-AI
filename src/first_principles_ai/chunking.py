from dataclasses import asdict, dataclass
import re

from .arabic_text import clean_text

@dataclass(frozen=True)
class Chunk:
    text: str
    index: int
    document_id: str
    section_path: tuple[str, ...]
    kind: str
    start_char: int
    end_char: int
    def to_dict(self):
        d = asdict(self)
        d["section_path"] = list(self.section_path)
        return d

HEADING = re.compile(r"^\\s{0,3}(#{1,6})\\s+(.+?)\\s*$")
FENCE = re.compile(r"^\\s*(?:\\x60{3}|~{3})")
LIST = re.compile(r"^\\s*(?:[-*+]\\s|\\d+[.)]\\s)")
TABLE = re.compile(r"^\\s*\\|.*\\|\\s*$")
BOUNDARY = re.compile(r"(?<=[.!?؟۔؛])(?:[\\\"'»”)]*)\\s+(?=[\\w\\u0600-\\u06FF«“(])")

def split_sentences(text):
    return [p.strip() for p in BOUNDARY.split(text.strip()) if p.strip()]

def _blocks(text):
    lines = text.replace("\\r\\n", "\\n").replace("\\r", "\\n").split("\\n")
    out, buf, kind, fenced = [], [], None, False
    def flush():
        nonlocal buf, kind
        if buf:
            value = "\\n".join(buf).strip()
            if value:
                out.append((value, kind or "paragraph"))
        buf, kind = [], None
    for line in lines:
        if not line.strip():
            if not fenced:
                flush()
            else:
                buf.append(line)
            continue
        if FENCE.match(line):
            if not fenced:
                flush()
                buf, kind, fenced = [line], "code", True
            else:
                buf.append(line)
                flush()
                fenced = False
            continue
        if fenced:
            buf.append(line)
            continue
        heading = HEADING.match(line)
        if heading:
            flush()
            out.append((line.strip(), "heading", len(heading.group(1)), heading.group(2).strip()))
        elif TABLE.match(line):
            if kind != "table":
                flush()
                kind = "table"
            buf.append(line)
        elif LIST.match(line):
            if kind != "list":
                flush()
                kind = "list"
            buf.append(line)
        else:
            if kind not in (None, "paragraph"):
                flush()
            kind = "paragraph"
            buf.append(line)
    flush()
    return out

def _pack(units, max_chars, overlap_units, min_chars):
    result, current = [], []
    for unit in units:
        if current and len("\\n".join(current + [unit])) > max_chars:
            result.append("\\n".join(current))
            current = current[-overlap_units:] if overlap_units else []
        current.append(unit)
    if current:
        result.append("\\n".join(current))
    if len(result) > 1 and len(result[-1]) < min_chars:
        merged = result[-2] + "\\n" + result[-1]
        if len(merged) <= max_chars:
            result[-2:] = [merged]
    return result

def chunk_document(text, *, document_id="document", max_chars=900, overlap_units=1, min_chars=120, normalize_arabic=False):
    """Structure-aware chunking; optional conservative Arabic Unicode normalization.

    Atomic tables/lists/code may exceed max_chars. Normalization is opt-in to
    preserve source text and offsets by default.
    """
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    if overlap_units < 0 or min_chars < 0:
        raise ValueError("overlap_units and min_chars must be nonnegative")
    if normalize_arabic:
        text = clean_text(text)
    sections, pending, rows = [], None, []
    for block in _blocks(text):
        value, kind = block[0], block[1]
        if kind == "heading":
            level, title = block[2], block[3]
            sections = sections[:level - 1] + [title]
            pending = value
            continue
        units = [value] if kind in {"code", "table", "list"} else (split_sentences(value) or [value])
        for piece in _pack(units, max_chars, overlap_units, min_chars):
            if pending:
                piece = pending + "\\n" + piece
                pending = None
            rows.append((piece, kind, tuple(sections)))
    if pending:
        rows.append((pending, "heading", tuple(sections)))
    chunks, offset = [], 0
    for index, (value, kind, path) in enumerate(rows):
        chunks.append(Chunk(value, index, document_id, path, kind, offset, offset + len(value)))
        offset += len(value)
    return chunks

def recursive_split(text, *, max_chars=900):
    """Simple recursive baseline for comparison."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    output = []
    for paragraph in text.split("\\n\\n"):
        if len(paragraph) <= max_chars:
            output.append(paragraph)
            continue
        current = ""
        for word in paragraph.split(" "):
            candidate = (current + " " + word).strip()
            if current and len(candidate) > max_chars:
                output.append(current)
                current = word
            else:
                current = candidate
        if current:
            output.append(current)
    return output
