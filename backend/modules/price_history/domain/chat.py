"""Reads an exported WhatsApp chat (FR-02-24, step 6c decisions).

Two formats are supported:

* ``.txt`` exported by WhatsApp: ``[10/9/26, 10:05:57 AM] Name: text`` (iPhone) or
  ``9/10/26, 10:05 - Name: text`` (Android). The day/month order depends on the phone: it is
  detected when some number is greater than 12; otherwise the user must choose it.
* ``.md`` (a converted chat): ``## October 9, 2026`` headings and ``[10:05 AM] **Name:** text``.

A message may span several lines. System notices (encryption, omitted media) are dropped.
"""

import re
from dataclasses import dataclass, field
from datetime import date, time
from enum import StrEnum

from modules.shared_kernel.domain.exceptions import ValidationError

#: The person who exported the chat (the company) appears with one of these names.
SELF_NAMES = frozenset({"tú", "tu", "you", "yo"})

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}  # fmt: skip

_MERIDIEM = r"(?:\s*([ap])\.?\s?m\.?)?"
_TXT_IOS = re.compile(
    r"^‎?\[(\d{1,2})/(\d{1,2})/(\d{2,4}),?\s+(\d{1,2}):(\d{2})(?::\d{2})?"
    + _MERIDIEM
    + r"\]\s?(.*)$",
    re.IGNORECASE,
)
_TXT_ANDROID = re.compile(
    r"^‎?(\d{1,2})/(\d{1,2})/(\d{2,4}),?\s+(\d{1,2}):(\d{2})(?::\d{2})?"
    + _MERIDIEM
    + r"\s+-\s(.*)$",
    re.IGNORECASE,
)
_TXT_SENDER = re.compile(r"^([^:\n]{1,60}):\s(.*)$", re.DOTALL)
_MD_DAY = re.compile(r"^##\s+(.+?)\s*$")
_MD_MESSAGE = re.compile(
    r"^\[(\d{1,2}):(\d{2})(?::\d{2})?" + _MERIDIEM + r"\]\s+\*\*(.+?):\*\*\s?(.*)$", re.IGNORECASE
)
_MD_SYSTEM = re.compile(r"^\[[^\]]+\]\s+__.*__\s*$")
_OMITTED = re.compile(
    r"<[^>]*omitid[oa][^>]*>|\[(?:imagen|mensaje de voz|video|audio|sticker|documento|gif)[^\]]*\]",
    re.IGNORECASE,
)
_SYSTEM_TEXT = re.compile(r"cifrados de extremo a extremo|end-to-end encrypted", re.IGNORECASE)


class ChatFormat(StrEnum):
    TXT = "TXT"
    MD = "MD"


class DateOrder(StrEnum):
    DAY_MONTH = "DMY"  # "día/mes"
    MONTH_DAY = "MDY"  # "mes/día"


class UnknownChatFormat(ValidationError):
    def __init__(self) -> None:
        super().__init__(
            {"file": ["No se reconoce el formato del chat."]},
            "No se reconoce el formato del chat. Use el archivo .txt que exporta WhatsApp "
            "(«Exportar chat» → «Sin archivos») o un .md con el mismo contenido.",
        )


class DateOrderRequired(ValidationError):
    code = "DATE_ORDER_REQUIRED"

    def __init__(self) -> None:
        super().__init__(
            {"date_order": ["Indique si las fechas del chat están como día/mes o mes/día."]},
            "No se puede saber si las fechas del chat están escritas como día/mes o mes/día. "
            "Elija el formato y vuelva a subir el archivo.",
        )


@dataclass(slots=True)
class ChatMessage:
    day: date
    at: time
    sender: str
    text: str
    from_company: bool = field(default=False)


def _hour(hour: str, minute: str, meridiem: str | None) -> time:
    h, m = int(hour), int(minute)
    if meridiem:
        h = h % 12 + (12 if meridiem.lower() == "p" else 0)
    if not (0 <= h < 24 and 0 <= m < 60):
        raise UnknownChatFormat()
    return time(h, m)


def _year(raw: str) -> int:
    value = int(raw)
    return value + 2000 if value < 100 else value


def _clean(text: str) -> str:
    return _OMITTED.sub("", text).strip()


def _finish(messages: list[ChatMessage]) -> list[ChatMessage]:
    result = []
    for message in messages:
        message.text = _clean(message.text)
        if message.text and not _SYSTEM_TEXT.search(message.text):
            message.from_company = message.sender.strip().lower() in SELF_NAMES
            result.append(message)
    if not result:
        raise UnknownChatFormat()
    return result


def detect_format(file_name: str, text: str) -> ChatFormat:
    if file_name.lower().endswith(".md") or (
        re.search(r"^##\s", text, re.MULTILINE) and "**" in text
    ):
        return ChatFormat.MD
    return ChatFormat.TXT


def _detect_order(pairs: list[tuple[int, int]]) -> DateOrder | None:
    first_big = any(a > 12 for a, _ in pairs)
    second_big = any(b > 12 for _, b in pairs)
    if first_big and second_big:
        raise UnknownChatFormat()
    if first_big:
        return DateOrder.DAY_MONTH
    if second_big:
        return DateOrder.MONTH_DAY
    return None


def parse_txt(text: str, date_order: DateOrder | None = None) -> list[ChatMessage]:
    raw: list[tuple[tuple[int, int, int], time, str]] = []  # (a, b, year), time, rest
    for line in text.splitlines():
        match = _TXT_IOS.match(line) or _TXT_ANDROID.match(line)
        if match:
            a, b, y, hh, mm, meridiem, rest = match.groups()
            raw.append(((int(a), int(b), _year(y)), _hour(hh, mm, meridiem), rest))
        elif raw:
            (numbers, at, rest) = raw[-1]
            raw[-1] = (numbers, at, f"{rest}\n{line}")
    if not raw:
        raise UnknownChatFormat()
    detected = _detect_order([(a, b) for (a, b, _), _, _ in raw])
    order = detected or date_order
    if order is None:
        raise DateOrderRequired()
    messages = []
    for (a, b, year), at, rest in raw:
        day, month = (a, b) if order is DateOrder.DAY_MONTH else (b, a)
        try:
            when = date(year, month, day)
        except ValueError as error:
            raise UnknownChatFormat() from error
        sender_match = _TXT_SENDER.match(rest)
        if sender_match is None or rest.startswith("- "):
            continue  # system notice without a sender
        sender, body = sender_match.groups()
        messages.append(ChatMessage(when, at, sender.strip(), body))
    return _finish(messages)


def _md_day(heading: str) -> date | None:
    words = re.findall(r"[a-záéíóúñ]+|\d+", heading.lower())
    month = next((MONTHS[w] for w in words if w in MONTHS), None)
    numbers = [int(w) for w in words if w.isdigit()]
    year = next((n for n in numbers if n > 1900), None)
    day = next((n for n in numbers if 1 <= n <= 31), None)
    if month is None or year is None or day is None:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_md(text: str) -> list[ChatMessage]:
    messages: list[ChatMessage] = []
    current_day: date | None = None
    for line in text.splitlines():
        heading = _MD_DAY.match(line)
        if heading:
            current_day = _md_day(heading.group(1))
            continue
        if _MD_SYSTEM.match(line):
            continue
        match = _MD_MESSAGE.match(line)
        if match and current_day is not None:
            hh, mm, meridiem, sender, body = match.groups()
            messages.append(ChatMessage(current_day, _hour(hh, mm, meridiem), sender.strip(), body))
        elif messages and not line.startswith(("# ", "---")):
            messages[-1].text += f"\n{line}"
    return _finish(messages)


def parse_chat(file_name: str, text: str, date_order: DateOrder | None = None) -> list[ChatMessage]:
    if detect_format(file_name, text) is ChatFormat.MD:
        return parse_md(text)
    return parse_txt(text, date_order)
