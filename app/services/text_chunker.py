"""将长文本切分为适合向量检索的片段。"""

import re
from typing import List

# 单块最大字符数（与 RAG 请求体大小平衡）
DEFAULT_MAX_CHUNK = 700
DEFAULT_OVERLAP = 80
CHUNKER_VERSION = 'structural-v3'
PARAGRAPH_CHUNKER_VERSION = 'paragraph-v2'
PARAGRAPH_MAX_CHUNK = 380
_PARAGRAPH_BREAK = re.compile(r'\n[ \t]*\n+')
_SENTENCE_BREAK = re.compile(r'[。！？；!?]+[”’」』）)]*|[.;](?=\s)|\n')
_STRUCTURAL_MARKER = re.compile(
    r'^\[第[ \t]*\d+[ \t]*(?:页|张幻灯片)\](?=[ \t]*\r?$)|^#{1,3} .+', re.MULTILINE)


def chunk_text(text: str, max_len: int = DEFAULT_MAX_CHUNK, overlap: int = DEFAULT_OVERLAP) -> List[str]:
    if max_len < 1 or overlap < 0 or overlap >= max_len:
        raise ValueError('Chunk overlap must be smaller than the positive chunk size')
    if not text or not text.strip():
        return []
    text = text.strip()
    if len(text) <= max_len:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_len, len(text))
        piece = text[start:end]
        # 在块内尽量在句号、换行处截断
        if end < len(text):
            for sep in ("\n\n", "\n", "。", "；", ". ", "; "):
                idx = piece.rfind(sep)
                if idx > max_len // 3:
                    piece = piece[: idx + len(sep)]
                    end = start + len(piece)
                    break
        chunks.append(piece.strip())
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return [c for c in chunks if c]


def _paragraph_end(text: str, start: int, limit: int) -> int:
    window = text[start:limit]
    # Keep full paragraphs when they fill a reasonable share of the block.
    paragraph_end = max((m.end() for m in _PARAGRAPH_BREAK.finditer(window)), default=0)
    if paragraph_end >= PARAGRAPH_MAX_CHUNK // 3:
        return start + paragraph_end
    sentence_end = max((m.end() for m in _SENTENCE_BREAK.finditer(window)), default=0)
    if sentence_end >= PARAGRAPH_MAX_CHUNK // 3:
        return start + sentence_end
    return limit


def chunk_records(text: str, *, paragraph: bool = False) -> list[dict]:
    # Structural boundaries take priority over target size. Never label text from
    # two different pages as if it belonged to just one of them.
    records = []
    text = text or ''
    markers = list(_STRUCTURAL_MARKER.finditer(text))
    boundaries = sorted({0, len(text), *(m.start() for m in markers)})
    labels = {m.start(): m.group(0).rstrip() for m in markers}
    page, heading = '', ''
    for left, right in zip(boundaries, boundaries[1:]):
        label = labels.get(left, '')
        cursor = left
        if label.startswith('['):
            page, heading = label, ''
            cursor += len(label)
        elif label:
            heading = label
        max_chunk = PARAGRAPH_MAX_CHUNK if paragraph else DEFAULT_MAX_CHUNK
        while cursor < right:
            end = min(cursor + max_chunk, right)
            if paragraph and end < right:
                end = _paragraph_end(text, cursor, end)
            elif end < right:
                piece = text[cursor:end]
                for sep in ('\n\n', '\n', '。', '；', '. ', '; '):
                    pos = piece.rfind(sep)
                    if pos > DEFAULT_MAX_CHUNK // 3:
                        end = cursor + pos + len(sep)
                        break
            raw = text[cursor:end]
            piece = raw.strip()
            start = cursor + len(raw) - len(raw.lstrip())
            if piece:
                records.append({'chunk_index': len(records), 'content': piece,
                    'location': ' · '.join(filter(None, (page, heading))) or f'原文字符 {start + 1}–{start + len(piece)}',
                    'start_offset': start, 'end_offset': start + len(piece)})
                if paragraph:
                    records[-1]['heading'] = heading.lstrip('# ').strip()
            if end >= right:
                break
            cursor = end if paragraph else max(cursor + 1, end - DEFAULT_OVERLAP)
    return records
