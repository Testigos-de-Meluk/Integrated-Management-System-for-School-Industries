"""Outbound ports of the Reports module (other modules are reached through their inbound ports,
which the application uses directly)."""

from abc import ABC, abstractmethod

from modules.reports.ports.inbound.reports import WeeklyReportView


class ReportPdfRenderer(ABC):
    @abstractmethod
    def render(self, report: WeeklyReportView) -> bytes: ...
