"""Weekly report PDF with ReportLab (the same library as the quotation PDFs)."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from modules.reports.ports.inbound.reports import WeeklyReportView
from modules.reports.ports.outbound.ports import ReportPdfRenderer


def _cop(value) -> str:
    return "$" + f"{int(value):,}".replace(",", ".")


def _table(rows: list[list[str]], widths: list[float]) -> Table:
    table = Table(rows, colWidths=widths)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


class ReportLabWeeklyReport(ReportPdfRenderer):
    def render(self, report: WeeklyReportView) -> bytes:
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm
        )
        styles = getSampleStyleSheet()
        period = f"{report.first_day:%d/%m/%Y} al {report.last_day:%d/%m/%Y}"
        rate = (
            f"{report.approval_rate:.1f} %".replace(".", ",")
            if report.approval_rate is not None
            else "—"
        )
        response = (
            f"{report.average_response_business_days:.1f} días hábiles".replace(".", ",")
            if report.average_response_business_days is not None
            else "—"
        )
        story = [
            Paragraph("Industrias Escolares · Informe semanal", styles["Title"]),
            Paragraph(f"Semana del {period}", styles["Normal"]),
            Spacer(1, 0.5 * cm),
            Paragraph("Cotizaciones", styles["Heading2"]),
            _table(
                [
                    ["Indicador", "Valor"],
                    ["Solicitudes recibidas", str(report.received)],
                    ["Aprobadas", str(report.approved)],
                    ["Rechazadas", str(report.rejected)],
                    ["Recibidas que siguen pendientes", str(report.still_pending)],
                    ["Tasa de aprobación", rate],
                    ["Monto aprobado (IVA incluido)", _cop(report.approved_total)],
                    ["Tiempo promedio de respuesta", response],
                ],
                [9 * cm, 6 * cm],
            ),
            Spacer(1, 0.4 * cm),
            Paragraph("Órdenes de trabajo", styles["Heading2"]),
            _table(
                [
                    ["Indicador", "Valor"],
                    ["Generadas", str(report.work_orders_generated)],
                    ["Exportadas a Odoo", str(report.work_orders_exported)],
                    ["Despachadas", str(report.work_orders_dispatched)],
                    ["Despachadas a tiempo", str(report.dispatched_on_time)],
                    ["Despachadas con atraso", str(report.dispatched_late)],
                    ["Anuladas", str(report.work_orders_cancelled)],
                ],
                [9 * cm, 6 * cm],
            ),
            Spacer(1, 0.4 * cm),
            Paragraph("Productos más cotizados", styles["Heading2"]),
        ]
        if report.top_products:
            story.append(
                _table(
                    [["Código", "Producto", "Cotizaciones", "Unidades"]]
                    + [
                        [
                            escape(p.code),
                            Paragraph(escape(p.description), styles["BodyText"]),
                            str(p.quotations),
                            str(p.units),
                        ]
                        for p in report.top_products
                    ],
                    [3 * cm, 8 * cm, 2.5 * cm, 2.5 * cm],
                )
            )
        else:
            story.append(Paragraph("No se recibieron cotizaciones esta semana.", styles["Normal"]))
        doc.build(story)
        return buffer.getvalue()
