"""When automatic recall is allowed to run: first turn of a session or a clear topic shift.

Heuristic (documented in the README): a turn's content words are compared with the words of the session's
current topic. The first non-trivial turn always qualifies. Later turns qualify only when they have at
least three content words and fewer than 25% of them already belong to the topic. A qualifying turn
replaces the topic; any other turn extends it (capped), so slow drift never re-triggers recall."""

from __future__ import annotations

import re
from collections import OrderedDict

_TRIVIAL = re.compile(
    r"^(yes|no|ok|okay|sure|thanks|thank you|y|n|yep|nope|yeah|nah|hi|hey|hello|yo|sup|continue|go ahead|do it|proceed|got it|cool|nice|great|done|next|lgtm|k)[\s!?.:;,\"'~()\[\]{}<>*`]*$",
    re.IGNORECASE,
)
_STOPWORDS = frozenset(
    "a an and are as at be but by can could do does for from had has have how i if in into is it its me my no not of on or our "
    "please so than that the their them then there these they this to up us was we were what when where which who why will with would you your "
    "ang ng sa na at ay mga ko mo ka ako ikaw siya kami tayo ito iyon yung po ba lang din rin pa naman para kung".split()
)
SHIFT_OVERLAP = 0.25
MIN_SHIFT_TERMS = 3
MAX_TOPIC_TERMS = 80
MAX_SESSIONS = 64


def is_trivial(text: str) -> bool:
    stripped = (text or "").strip()
    return not stripped or stripped.startswith("/") or bool(_TRIVIAL.match(stripped))


def content_terms(text: str) -> set[str]:
    return {word for word in re.findall(r"\w+", (text or "").casefold()) if len(word) > 2 and word not in _STOPWORDS}


class TopicGate:
    def __init__(self) -> None:
        self._topics: "OrderedDict[str, set[str]]" = OrderedDict()

    def should_recall(self, session_id: str, text: str) -> bool:
        if is_trivial(text):
            return False
        terms = content_terms(text)
        if not terms:
            return False
        topic = self._topics.get(session_id)
        if topic is None:
            self._topics[session_id] = terms
            while len(self._topics) > MAX_SESSIONS:
                self._topics.popitem(last=False)
            return True
        if len(terms) >= MIN_SHIFT_TERMS and len(terms & topic) / len(terms) < SHIFT_OVERLAP:
            self._topics[session_id] = terms
            return True
        if len(topic) < MAX_TOPIC_TERMS:
            topic |= terms
        return False
