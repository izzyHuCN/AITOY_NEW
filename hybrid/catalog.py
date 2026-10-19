"""Bounded, portable binary catalog, shared with the MCU reader."""
from __future__ import annotations
from dataclasses import dataclass
import struct
import zlib

HEADER = struct.Struct("<4sHHIII")
MAX_RECORDS = 64
MAX_CATALOG_BYTES = 65536
MAX_QUERY_BYTES = 256
NEGATIONS = ("不要", "不想", "不是", "没有", "别", "不要再")
PUNCTUATION = "，。！？、；：‘’“”（）【】《》,.!?;:'\"()[]<>-—_"

def normalize(text: str) -> str:
    out = []
    for ch in text:
        n = ord(ch)
        if 0xFF01 <= n <= 0xFF5E:
            ch = chr(n - 0xFEE0)
        if ch in " \t\r\n\u3000" or ch in PUNCTUATION:
            continue
        if "A" <= ch <= "Z":
            ch = chr(ord(ch) + 32)
        out.append(ch)
    return "".join(out)

def dice(a: str, b: str) -> int:
    if a == b:
        return 1000
    if len(a) < 2 or len(b) < 2:
        return 0
    aa = [a[i:i+2] for i in range(len(a)-1)]
    bb = [b[i:i+2] for i in range(len(b)-1)]
    hits = 0
    for item in aa:
        if item in bb:
            hits += 1
            bb.remove(item)
    return 2000 * hits // (len(a) + len(b) - 2)

@dataclass(frozen=True)
class Record:
    answer_id: str
    pattern: str
    text: str
    audio_id: str
    required_any: str = ""
    forbidden: str = ""
    kind: str = "answer"

@dataclass(frozen=True)
class Match:
    record: Record | None
    score: int = 0
    second_score: int = 0
    reason: str = "no_match"

def _field(value: str) -> bytes:
    raw = value.encode("utf-8")
    if len(raw) > 2048:
        raise ValueError("catalog field too large")
    return struct.pack("<H", len(raw)) + raw

def compile_catalog(role: str, locale: str, version: int, records: list[Record]) -> bytes:
    if not 0 < len(records) <= MAX_RECORDS or not 0 < version <= 0xFFFFFFFF:
        raise ValueError("invalid catalog size/version")
    ids = {}
    body = _field(role) + _field(locale)
    for r in records:
        if r.kind not in ("answer", "fallback") or not r.answer_id or not r.audio_id:
            raise ValueError("invalid record")
        if r.kind == "answer" and (not r.pattern or len(normalize(r.pattern).encode()) > MAX_QUERY_BYTES):
            raise ValueError("invalid query pattern")
        identity = (r.text, r.audio_id, r.kind)
        if r.answer_id in ids and ids[r.answer_id] != identity:
            raise ValueError("answer aliases disagree")
        ids[r.answer_id] = identity
        body += b"".join(_field(x) for x in (r.answer_id, normalize(r.pattern), r.text,
            r.audio_id, "|".join(normalize(x) for x in r.required_any.split("|") if x),
            "|".join(normalize(x) for x in r.forbidden.split("|") if x), r.kind))
    raw = HEADER.pack(b"ATKB", 1, len(records), version, len(body), zlib.crc32(body)) + body
    if len(raw) > MAX_CATALOG_BYTES:
        raise ValueError("catalog exceeds flash prototype limit")
    return raw

class Catalog:
    def __init__(self, raw: bytes, role: str, locale: str):
        if len(raw) < HEADER.size or len(raw) > MAX_CATALOG_BYTES:
            raise ValueError("invalid catalog length")
        magic, schema, count, self.version, size, crc = HEADER.unpack_from(raw)
        body = raw[HEADER.size:]
        if magic != b"ATKB" or schema != 1 or not self.version or not 0 < count <= MAX_RECORDS:
            raise ValueError("invalid catalog header")
        if size != len(body) or zlib.crc32(body) != crc:
            raise ValueError("catalog integrity failure")
        offset = 0
        def field():
            nonlocal offset
            if offset + 2 > len(body):
                raise ValueError("truncated field")
            n = struct.unpack_from("<H", body, offset)[0]
            offset += 2
            if n > 2048 or offset + n > len(body):
                raise ValueError("invalid field")
            value = body[offset:offset+n].decode("utf-8", errors="strict")
            offset += n
            return value
        self.role, self.locale = field(), field()
        if (self.role, self.locale) != (role, locale):
            raise ValueError("wrong persona or language")
        self.records = [Record(*(field() for _ in range(7))) for _ in range(count)]
        if offset != len(body) or any(r.kind not in ("answer", "fallback") for r in self.records):
            raise ValueError("invalid catalog body")
        self.fallbacks = list({r.answer_id: r for r in self.records if r.kind == "fallback"}.values())
        if not self.fallbacks:
            raise ValueError("missing offline fallback")

    def intent(self, intent_id: str, confidence_milli: int = 1000) -> Match:
        if not 650 <= confidence_milli <= 1000:
            return Match(None,reason='low_asr_confidence')
        for row in self.records:
            if row.kind=='answer' and row.answer_id==intent_id:
                return Match(row,confidence_milli,0,'local_intent')
        return Match(None,reason='unknown_intent')

    def match(self, text: str, confidence_milli: int = 1000,
              threshold: int = 700, margin: int = 120) -> Match:
        try:
            valid = isinstance(text, str) and len(text.encode("utf-8")) <= MAX_QUERY_BYTES
        except UnicodeError:
            valid = False
        if not valid:
            return Match(None, reason="invalid_input")
        if not 0 <= confidence_milli <= 1000 or confidence_milli < 650:
            return Match(None, reason="low_asr_confidence")
        q = normalize(text)
        if not q:
            return Match(None, reason="empty_input")
        best_by_id = {}
        for r in self.records:
            if r.kind != "answer":
                continue
            exact = q == r.pattern
            if not exact and any(n in q for n in NEGATIONS):
                continue
            if r.required_any and not any(x in q for x in r.required_any.split("|")):
                continue
            if r.forbidden and any(x in q for x in r.forbidden.split("|")):
                continue
            score = dice(q, r.pattern)
            previous = best_by_id.get(r.answer_id)
            if previous is None or score > previous[0]:
                best_by_id[r.answer_id] = (score, r)
        ranked = sorted(best_by_id.values(), key=lambda x: (-x[0], x[1].answer_id))
        if not ranked:
            return Match(None)
        score, record = ranked[0]
        second = ranked[1][0] if len(ranked) > 1 else 0
        if score < threshold:
            return Match(None, score, second, "below_threshold")
        if score - second < margin:
            return Match(None, score, second, "ambiguous")
        return Match(record, score, second, "local_match")
