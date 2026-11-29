"""Removes personal data before anything is sent to the AI (Law 1581, step 6c decision C).

* Senders become roles: "Empresa" (who exported the chat) or "Cliente".
* The participants' names are removed wherever they appear in the text.
* Names after courtesy words ("Sr.", "Doña"…) or introductions ("mi nombre es", "habla"…).
* Emails and phone or document numbers (10 or more digits without thousands separators). Prices
  such as ``$297,500`` or ``297.500`` are kept.

This reduces the risk a lot but cannot guarantee that no name is left: the chat is free text.
That residual risk was accepted (step 6c decisions); only fragments around a price are sent.
"""

import re

from .chat import ChatMessage

COMPANY = "Empresa"
CUSTOMER = "Cliente"
NAME_MARK = "[nombre]"
DATA_MARK = "[dato omitido]"

_WORD = r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]+"
_CAPITALIZED = r"[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑÜáéíóúñü]*"
_COURTESY = re.compile(
    r"\b(Sr\.?|Sra\.?|Srta\.?|Señor|Señora|Señorita|Don|Doña|Dr\.?|Dra\.?|Ing\.?|Lic\.?|Prof\.?)"
    rf"\s+{_CAPITALIZED}(?:\s+{_CAPITALIZED}){{0,3}}"
)
_INTRODUCTION = re.compile(
    r"\b(mi nombre es|me llamo|habla con|habla|le habla|te habla|le atiende|te atiende|"
    r"soy|con gusto le atiende|lo saluda|la saluda)\s+"
    rf"{_WORD}(?:\s+{_WORD}){{0,2}}",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
#: 10+ digits written without thousands separators (phones, ID numbers, NITs). "$" excluded.
_LONG_NUMBER = re.compile(r"(?<![$\d.,])\+?\d(?:[\s\-()]?\d){9,}(?![\d.,])")


def _name_patterns(names: set[str]) -> list[re.Pattern]:
    words: set[str] = set()
    for name in names:
        words.add(name)
        words.update(part for part in re.findall(_WORD, name) if len(part) >= 3)
    ordered = sorted(words, key=len, reverse=True)
    return [re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE) for word in ordered]


def anonymize_text(text: str, names: set[str]) -> str:
    result = _EMAIL.sub(DATA_MARK, text)
    result = _LONG_NUMBER.sub(DATA_MARK, result)
    result = _COURTESY.sub(lambda m: f"{m.group(1)} {NAME_MARK}", result)
    result = _INTRODUCTION.sub(lambda m: f"{m.group(1)} {NAME_MARK}", result)
    for pattern in _name_patterns(names):
        result = pattern.sub(NAME_MARK, result)
    return re.sub(r"(\[nombre\]\s*){2,}", f"{NAME_MARK} ", result).strip()


def anonymize(messages: list[ChatMessage]) -> list[ChatMessage]:
    """Copies of the messages with roles instead of names and the text cleaned."""
    names = {m.sender for m in messages if not m.from_company}
    return [
        ChatMessage(
            day=m.day,
            at=m.at,
            sender=COMPANY if m.from_company else CUSTOMER,
            text=anonymize_text(m.text, names),
            from_company=m.from_company,
        )
        for m in messages
    ]
