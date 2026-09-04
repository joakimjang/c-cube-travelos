"""Grounded Q&A over the content layer.

SCAFFOLD: keyword retrieval only. It gathers candidate passages from the
DocentNote + LocalGuides + PointOfInterest, ranks them by overlap with the
question, and returns the best ones **verbatim, attributed**. It never
paraphrases or invents (spec §12).

The LLM step — compose a fluent answer *from* `passages`, still grounded and
still citing them — is a later seam, deliberately not wired here.
"""

from __future__ import annotations

import re

from backend.content.models import (
    AnswerPassage,
    AskResponse,
    DocentNote,
    LocalGuide,
    PointOfInterest,
)

_STOP = {
    # EN
    "the", "a", "an", "is", "are", "was", "were", "of", "to", "in", "on", "at", "for",
    "and", "or", "but", "if", "it", "this", "that", "these", "those", "with", "as", "by",
    "do", "does", "did", "how", "what", "why", "when", "where", "who", "can", "should",
    "i", "you", "we", "they", "my", "your", "there", "here", "about", "from", "be",
    # KO particles / common
    "은", "는", "이", "가", "을", "를", "에", "의", "도", "로", "으로", "와", "과",
    "요", "나요", "은가요", "인가요", "어떻게", "무엇", "뭐", "왜", "언제", "어디",
}


# SCAFFOLD: a tiny KO->EN travel-term bridge so a Korean question can match
# English content. The real system uses translation / multilingual embeddings.
_KO_EN = {
    "갤러리": "gallery", "위층": "gallery upstairs", "돔": "dome", "모자이크": "mosaic",
    "사진": "photo photograph", "포토": "photo", "촬영": "photo",
    "입장": "entrance ticket", "티켓": "ticket", "표": "ticket", "예약": "booking reservation",
    "취소": "cancellation refund", "환불": "refund",
    "픽업": "pickup", "가이드": "guide", "언어": "language english",
    "화장실": "toilet", "물": "water", "줄": "queue line", "대기": "queue wait",
    "흥정": "bargain bargaining negotiable", "가격": "price", "쇼핑": "shopping shop",
    "음식": "food eat", "식사": "meal food", "아침": "breakfast", "케밥": "kebab",
    "차": "tea", "커피": "coffee", "환전": "money exchange cash",
    "모스크": "mosque", "사원": "mosque", "복장": "dress cover", "신발": "shoes",
    "지도": "map", "길": "way route directions", "교통": "transport",
    "얼마나": "how long duration", "시간": "time hours", "언제": "when time",
}


def _tokens(text: str) -> list[str]:
    low = text.lower()
    extra: list[str] = []
    for ko, en in _KO_EN.items():
        if ko in low:
            extra.extend(en.split())
    raw = re.findall(r"[0-9A-Za-z가-힣]+", low) + extra
    return [t for t in raw if len(t) > 1 and t not in _STOP]


_SENTENCE_END = "[.!?。！？]"  # ASCII + CJK full stop + full-width ! ?


def _sentences(text: str) -> list[str]:
    parts = re.split(rf"(?<={_SENTENCE_END})\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 12]


def _score(passage: str, q_tokens: set[str]) -> float:
    p_tokens = _tokens(passage)
    if not p_tokens:
        return 0.0
    p_set = set(p_tokens)
    matched = q_tokens & p_set                       # distinct query terms covered
    if not matched:
        return 0.0
    freq = sum(1 for t in p_tokens if t in matched)  # + a little for repetition
    return len(matched) * 2 + freq / (len(p_tokens) ** 0.5)


def answer_question(
    question: str,
    *,
    note: DocentNote | None,
    guides: list[LocalGuide],
    poi: PointOfInterest | None,
) -> AskResponse:
    q = set(_tokens(question))
    candidates: list[AnswerPassage] = []

    if poi and poi.summary:
        candidates.append(AnswerPassage(text=poi.summary, source=poi.name, kind="poi"))
    if note:
        for s in _sentences(note.script):
            candidates.append(AnswerPassage(text=s, source=f"{note.headline}", kind="docent"))
        for h in note.highlights:
            candidates.append(AnswerPassage(text=h, source="Highlights", kind="highlight"))
        for d in note.dont_miss:
            candidates.append(AnswerPassage(text=d, source="놓치지 마세요", kind="dont_miss"))
        for m in note.media:
            if m.vantage:
                candidates.append(
                    AnswerPassage(
                        # "photo view spot" primes this to match "사진/촬영/어디서 봐요"
                        text=f"Best photo / view spot: {m.vantage} ({m.caption or 'this view'}).",
                        source="Docent · vantage",
                        kind="docent",
                    )
                )
        for r in note.review_excerpts:
            candidates.append(
                AnswerPassage(text=r.text, source=r.source or "traveller", kind="review")
            )
    for g in guides:
        src = f"길라잡이 · {g.topic.value}"
        if g.intro:
            candidates.append(AnswerPassage(text=g.intro, source=src, kind="guide"))
        for e in g.entries:
            candidates.append(AnswerPassage(text=f"{e.title}: {e.body}", source=src, kind="guide"))
            for t in e.tips:
                candidates.append(AnswerPassage(text=t, source=src, kind="guide"))

    ranked = sorted(candidates, key=lambda c: _score(c.text, q), reverse=True)
    top = [c for c in ranked if _score(c.text, q) > 0][:4]

    # generic follow-ups that make sense for any stop (UI locale is KO)
    followups: list[str] = []
    if note or poi:
        followups = ["여기서 놓치면 안 되는 게 뭐야?", "사진은 어디서 찍어?"]
    if guides and not note:
        followups = ["쇼핑할 때 흥정해도 돼?", "현지 사람들은 어떻게 먹어?"]

    return AskResponse(
        question=question,
        answer=top[0].text if top else None,
        passages=top,
        followups=followups,
        is_scaffold=True,
    )


def answer_photo(
    *,
    note: DocentNote | None,
    guides: list[LocalGuide],
    poi: PointOfInterest | None,
    caption: str | None = None,
) -> AskResponse:
    """A traveller uploads a photo of what's in front of them.

    SCAFFOLD: no vision model yet — we can't read the pixels. What we *can*
    do, grounded and attributed, is surface what travellers here most often
    wonder about: the docent highlights, the "don't miss" details, the best
    vantage point. If the traveller also typed something, that steers the
    ranking. The vision step (identify the object, then answer about *it*)
    is the later seam.
    """
    # if the traveller typed alongside the photo, let it steer retrieval
    if caption and caption.strip():
        steered = answer_question(caption, note=note, guides=guides, poi=poi)
        if steered.answer:
            steered.mode = "photo"
            steered.subject = poi.name if poi else (note.headline if note else None)
            return steered

    subject = poi.name if poi else (note.headline if note else None)
    passages: list[AnswerPassage] = []
    if note:
        for h in note.highlights:
            passages.append(AnswerPassage(text=h, source="Highlights", kind="highlight"))
        for m in note.media:
            if m.vantage:
                passages.append(
                    AnswerPassage(
                        text=f"Best photo / view spot: {m.vantage} ({m.caption or 'this view'}).",
                        source="Docent · vantage",
                        kind="docent",
                    )
                )
        for d in note.dont_miss:
            passages.append(AnswerPassage(text=d, source="놓치지 마세요", kind="dont_miss"))
        if not passages:
            for s in _sentences(note.script)[:2]:
                passages.append(AnswerPassage(text=s, source=note.headline, kind="docent"))
    elif poi and poi.summary:
        passages.append(AnswerPassage(text=poi.summary, source=poi.name, kind="poi"))
    elif guides:
        g = guides[0]
        if g.intro:
            passages.append(
                AnswerPassage(text=g.intro, source=f"길라잡이 · {g.topic.value}", kind="guide")
            )

    top = passages[:4]
    followups = ["이건 언제, 왜 지어졌어?", "여기서 꼭 봐야 할 디테일은?", "사진 잘 나오는 자리는?"]
    return AskResponse(
        question=caption.strip() if caption and caption.strip() else "[사진]",
        answer=top[0].text if top else None,
        passages=top,
        followups=followups,
        mode="photo",
        subject=subject,
        is_scaffold=True,
    )
