"""Safe rows for the Excel files (activity log, Odoo export)."""

from collections.abc import Iterable
from typing import Any

from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.worksheet.worksheet import Worksheet


def append_row(sheet: Worksheet, values: Iterable[Any]) -> None:
    """Adds a row where every text is only text. Always use it instead of ``sheet.append``.

    * openpyxl turns a text that starts with ``=`` into a formula, so what somebody typed would
      run on the computer of whoever opens the file. The text is kept exactly as it was: Odoo
      finds customers and products by it.
    * Excel does not support control characters and openpyxl refuses the whole file. In the
      insert-only activity log that would break the export for good: they are replaced.
    """
    sheet.append([ILLEGAL_CHARACTERS_RE.sub("�", v) if isinstance(v, str) else v for v in values])
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"
