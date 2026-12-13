"""Picks the parts of a chat worth sending to the AI: messages with a price plus their context.

Only fragments around a price leave the server, never the whole chat (step 6c decision C). The
context is needed: the price usually comes from the company and the quantity from an earlier
customer message (e.g. "descuento para 200 unidades" … "tiene un valor de $297,500").
"""

import re
from dataclasses import dataclass
from datetime import date

from .chat import ChatMessage

CONTEXT_MESSAGES = 8
MAX_FRAGMENT_CHARS = 2500

#: "$297,500", "$ 1.250.000", "297.500", "150 mil", "85k", "precio 95000".
_PRICE = re.compile(
    r"\$\s?\d|\b\d{1,3}(?:[.,]\d{3})+\b|\b\d+(?:[.,]\d+)?\s?(?:mil|k|millones?)\b|"
    r"\b(?:precio|valor|vale|cuesta|costo)\b[^\n]{0,40}?\d{4,9}\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Fragment:
    index: int
    observed_on: date  # date of the message that has the price
    text: str  # anonymized lines: "[2026-10-09 11:33] Empresa: …"


def has_price(text: str) -> bool:
    return bool(_PRICE.search(text))


def _line(message: ChatMessage) -> str:
    return f"[{message.day.isoformat()} {message.at:%H:%M}] {message.sender}: {message.text}"


def build_fragments(messages: list[ChatMessage]) -> list[Fragment]:
    """``messages`` must already be anonymized. One fragment per message with a price, with up
    to ``CONTEXT_MESSAGES`` earlier messages of the same day."""
    fragments: list[Fragment] = []
    for position, message in enumerate(messages):
        if not has_price(message.text):
            continue
        start = max(0, position - CONTEXT_MESSAGES)
        context = [m for m in messages[start:position] if m.day == message.day]
        text = "\n".join(_line(m) for m in [*context, message])
        fragments.append(Fragment(len(fragments), message.day, text[-MAX_FRAGMENT_CHARS:]))
    return fragments
