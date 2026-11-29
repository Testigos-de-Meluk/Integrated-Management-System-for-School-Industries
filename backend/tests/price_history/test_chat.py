"""Reading, anonymizing and fragmenting chats (no database). All chats here are invented."""

import io
import zipfile
from datetime import date, time

import pytest

from modules.price_history.application.price_history_service import read_chat_text
from modules.price_history.domain.anonymizer import anonymize, anonymize_text
from modules.price_history.domain.chat import (
    DateOrder,
    DateOrderRequired,
    UnknownChatFormat,
    parse_chat,
)
from modules.price_history.domain.fragments import build_fragments, has_price
from modules.shared_kernel.domain.exceptions import ValidationError

IOS_TXT = """Los mensajes y las llamadas están cifrados de extremo a extremo.
[3/5/26, 9:15:02 AM] Lucía Pardo: buenos días
[3/5/26, 9:15:03 AM] - Los mensajes y las llamadas están cifrados de extremo a extremo.
[3/5/26, 9:20:10 AM] Lucía Pardo: necesito 40 sillas escolares
[3/5/26, 9:30:44 AM] Tú: <imagen omitida> Hola Sra. Lucía Pardo, mi nombre es Tomás Rey.
[3/5/26, 9:31:00 AM] Tú: Te confirmo:

Silla escolar en polipropileno, $185,000 iva incluido
[3/5/26, 9:40:12 AM] Lucía Pardo: <mensaje de voz omitido>
"""

ANDROID_TXT = """25/4/26, 14:02 - Colegio Prueba: cuánto vale la mesa trapezoidal
25/4/26, 14:05 - Tú: Mesa trapezoidal 230.000 c/u
"""

MD = """# Exportación de chat de WhatsApp: @prueba
Fecha de exportación: May 4, 2026 at 6:00 PM

---

## May 3, 2026

[9:20 AM] **Lucía Pardo:** necesito 40 sillas escolares

[9:30 AM] __Los mensajes y las llamadas están cifrados de extremo a extremo.__

[9:31 AM] **Tú:** Te confirmo:

Silla escolar en polipropileno, $185,000 iva incluido
"""


def test_ios_txt_with_ambiguous_dates_needs_the_order():
    with pytest.raises(DateOrderRequired):
        parse_chat("chat.txt", IOS_TXT)
    messages = parse_chat("chat.txt", IOS_TXT, DateOrder.MONTH_DAY)
    assert [m.day for m in messages][:1] == [date(2026, 3, 5)]
    assert [m.from_company for m in messages] == [False, False, True, True]
    assert messages[1].at == time(9, 20)
    assert "Silla escolar en polipropileno" in messages[3].text  # multi-line message


def test_android_txt_detects_day_first_and_md_reads_headings():
    android = parse_chat("chat.txt", ANDROID_TXT)
    assert android[0].day == date(2026, 4, 25) and android[1].at == time(14, 5)
    md = parse_chat("chat.md", MD)
    assert [m.day for m in md] == [date(2026, 5, 3)] * 2
    assert md[1].from_company and "$185,000" in md[1].text  # system notice dropped


def test_unknown_format_is_refused():
    with pytest.raises(UnknownChatFormat):
        parse_chat("notas.txt", "Hola, esto no es un chat exportado.")


def test_anonymizer_removes_names_and_phones_but_keeps_prices():
    text = (
        "Hola Sra. Lucía Pardo, mi nombre es Tomás Rey, llame al 310 456 7890 o escriba a "
        "lucia@colegio.edu.co. Silla a $185,000 y mesa a 230.000"
    )
    clean = anonymize_text(text, {"Lucía Pardo"})
    for personal in ("Lucía", "Pardo", "Tomás", "Rey", "310 456 7890", "lucia@"):
        assert personal not in clean
    assert "$185,000" in clean and "230.000" in clean


def test_fragments_carry_context_and_only_price_messages():
    messages = anonymize(parse_chat("chat.txt", IOS_TXT, DateOrder.MONTH_DAY))
    fragments = build_fragments(messages)
    assert len(fragments) == 1
    text = fragments[0].text
    assert "Cliente: necesito 40 sillas" in text and "Empresa: Te confirmo" in text
    assert "Lucía" not in text and "Tomás" not in text
    assert has_price("vale 150 mil") and not has_price("para 200 unidades")


def test_iphone_zip_is_read_in_memory_and_bad_files_are_refused():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("_chat.txt", ANDROID_TXT)
    name, text = read_chat_text("Chat.zip", buffer.getvalue())
    assert name == "_chat.txt" and "Mesa trapezoidal" in text
    for file_name, content in (("chat.pdf", b"x"), ("chat.txt", b""), ("chat.zip", b"not a zip")):
        with pytest.raises(ValidationError):
            read_chat_text(file_name, content)
