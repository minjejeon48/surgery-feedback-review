"""학생 풀이를 프로그램이 기계적으로 나누고 S1, S2 … ID를 붙인다.

- AI는 학생 문장을 다시 쓰지 않고 ID만 고른다.
- 화면에는 항상 여기서 잘라 둔 '원문 그대로의 부분 문자열'을 표시한다.
- 분할 규칙은 단순한 문자열 규칙이며 문법 분석기가 아니다(RESEARCH_NOTES.md 참고).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 문장 경계: 마침표·물음표·느낌표 등 뒤의 공백, 또는 줄바꿈
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?。…])\s+|\n+")
# 절 경계: 이유·대조·나열 연결어미 뒤 (긴 표현을 먼저 둔다)
_CLAUSE_BOUNDARY = re.compile(
    r"(?:으니까|니까|으므로|므로|이므로|때문에|해서|어서|아서|는데|지만|으나|면서|고서)"
    r"(?=,?\s)"
)
# 쉼표 + 공백
_COMMA_BOUNDARY = re.compile(r",(?=\s)")
_MIN_CHARS = 4  # 공백 제외 글자 수가 이보다 적은 조각은 앞 조각에 붙인다

# '모르겠음'류 입력 판정
_UNKNOWN_PATTERNS = ["모르겠", "모름", "몰라", "모릅니다", "찍었", "찍음", "감으로", "기억이 안", "기억 안", "기억나지"]
_FILLER = ["잘", "정말", "전혀", "그냥", "솔직히", "음", "습니다", "어요", "아요", "요", "다", "네", "는데", "고", "서"]


@dataclass(frozen=True)
class Segment:
    id: str
    start: int
    end: int
    text: str


def _split_spans(text: str, pattern: re.Pattern, start: int, end: int, keep_delim: bool) -> list[tuple[int, int]]:
    spans, cursor = [], start
    for m in pattern.finditer(text, start, end):
        cut = m.end() if keep_delim else m.start()
        if cut > cursor:
            spans.append((cursor, cut))
        cursor = m.end()
    if cursor < end:
        spans.append((cursor, end))
    return spans


def _strip(text: str, s: int, e: int) -> tuple[int, int]:
    while s < e and text[s].isspace():
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    return s, e


def segment_reasoning(text: str) -> list[Segment]:
    """학생 풀이를 문장 → 절 단위로 나눈다. 각 조각은 원문의 정확한 부분 문자열이다."""
    if not text or not text.strip():
        return []
    spans: list[tuple[int, int]] = []
    for s, e in _split_spans(text, _SENTENCE_BOUNDARY, 0, len(text), keep_delim=False):
        for s2, e2 in _split_spans(text, _CLAUSE_BOUNDARY, s, e, keep_delim=True):
            for s3, e3 in _split_spans(text, _COMMA_BOUNDARY, s2, e2, keep_delim=True):
                s3, e3 = _strip(text, s3, e3)
                if e3 > s3:
                    spans.append((s3, e3))
    # 너무 짧은 조각은 앞 조각과 합친다(원문 범위를 그대로 이어 붙임)
    merged: list[tuple[int, int]] = []
    for s, e in spans:
        if merged and len(re.sub(r"\s", "", text[s:e])) < _MIN_CHARS:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    if len(merged) > 1 and len(re.sub(r"\s", "", text[merged[0][0]:merged[0][1]])) < _MIN_CHARS:
        merged[1] = (merged[0][0], merged[1][1])
        merged.pop(0)
    segments = [Segment(f"S{i}", s, e, text[s:e]) for i, (s, e) in enumerate(merged, 1)]
    for seg in segments:  # 불변 조건: 원문 부분 문자열
        assert text[seg.start:seg.end] == seg.text
    return segments


def is_no_reasoning(text: str) -> bool:
    """'모르겠습니다'처럼 풀이 내용이 사실상 없는 입력인지 판정한다.

    모름 표현이 있고, 그것과 군말을 빼면 남는 내용이 거의 없을 때만 True.
    예) '모르겠습니다' → True,  '잘 모르겠지만 간동맥이 더 중요할 것 같아서' → False
    """
    if not text or not text.strip():
        return True
    compact = re.sub(r"[\s.,!?~…·\-\"'()]+", "", text)
    if not any(p.replace(" ", "") in compact for p in _UNKNOWN_PATTERNS):
        return False
    rest = compact
    for p in sorted(_UNKNOWN_PATTERNS, key=len, reverse=True):
        rest = rest.replace(p.replace(" ", ""), "")
    for f in sorted(_FILLER, key=len, reverse=True):
        rest = rest.replace(f, "")
    rest = re.sub(r"(겠|음|어|았|었|했|함|해|습니|니다|입니|임)", "", rest)
    return len(rest) < 6
