/** Data layer of the reports (/api/reports/): home dashboard and weekly report. */
import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { api, downloadFile } from "@/shared/api/http";

export type Task = {
  kind: "REVIEW_QUOTATION" | "GENERATE_WORK_ORDER" | "OVERDUE_WORK_ORDER";
  id: string;
  reference: string;
  detail: string;
  since: string;
};

export type Dashboard = {
  pending_quotations: number | null;
  received_last_7_days: number | null;
  approved_without_order: number | null;
  pending_export: number | null;
  to_reconcile: number | null;
  overdue: number | null;
  pending_price_samples: number | null;
  backup: {
    latest_file_name: string | null;
    latest_created_at: string | null;
    latest_integrity: "VALID" | "CORRUPTED" | "NOT_VERIFIED" | null;
    corrupted: number;
  } | null;
  next_tasks: Task[];
  week: { first_day: string; last_day: string; received: number; approved: number; rejected: number; pending: number } | null;
  activity: { id: string; occurred_at: string; actor_name: string; action_label: string; entity_label: string; reference: string }[] | null;
};

export type WeeklyReport = {
  first_day: string;
  last_day: string;
  received: number;
  approved: number;
  rejected: number;
  still_pending: number;
  approval_rate: number | null;
  approved_total: string;
  average_response_business_days: number | null;
  work_orders_generated: number;
  work_orders_exported: number;
  work_orders_dispatched: number;
  dispatched_on_time: number;
  dispatched_late: number;
  work_orders_cancelled: number;
  top_products: { code: string; description: string; quotations: number; units: number }[];
};

export function useDashboard() {
  return useQuery({
    queryKey: ["reports", "dashboard"],
    queryFn: () => api.get<Dashboard>("/reports/dashboard/"),
    refetchInterval: 60_000,
  });
}

export function useWeeklyReport(week: string) {
  return useQuery({
    queryKey: ["reports", "weekly", week],
    queryFn: () => api.get<WeeklyReport>("/reports/weekly/", { week }),
    placeholderData: keepPreviousData,
  });
}

export function downloadWeeklyReport(week: string): Promise<void> {
  return downloadFile(`/reports/weekly/pdf/?week=${week}`, `IMSI-informe-semanal-${week}.pdf`);
}
