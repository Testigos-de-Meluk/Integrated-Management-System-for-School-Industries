/** Data layer of the activity log (/api/audit-log/): AUDIT_LOG_VIEW, read-only. */
import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { api, downloadFile, type Paginated } from "@/shared/api/http";

export type AuditEntry = {
  id: string;
  occurred_at: string;
  actor_type: "USER" | "SYSTEM" | "ANONYMOUS";
  actor_type_label: string;
  user_id: string | null;
  actor_name: string;
  targeted_account: boolean;
  action: string;
  action_label: string;
  entity_type: string;
  entity_label: string;
  entity_id: string;
  reference: string;
  reason: string;
  result: "SUCCESS" | "FAILURE";
  result_label: string;
};

export type AuditDetail = {
  entry: AuditEntry;
  source_ip: string | null;
  actor_label: string;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
};

export type Option = { value: string; label: string };
export type AuditOptions = { actions: Option[]; entity_types: Option[]; users: Option[] };

export type AuditFilters = {
  occurred_from: string;
  occurred_to: string;
  user_id: string;
  action: string;
  entity_type: string;
  result: string;
  text: string;
};

const KEY = ["audit-log"] as const;

export function useAuditEntries(filters: AuditFilters, page: number) {
  return useQuery({
    queryKey: [...KEY, "list", filters, page],
    queryFn: () => api.get<Paginated<AuditEntry>>("/audit-log/", { ...filters, page, page_size: 25 }),
    placeholderData: keepPreviousData,
  });
}

export function useAuditDetail(id: string | null) {
  return useQuery({
    queryKey: [...KEY, "detail", id],
    queryFn: () => api.get<AuditDetail>(`/audit-log/${id}/`),
    enabled: id !== null,
  });
}

export function useAuditOptions() {
  return useQuery({
    queryKey: [...KEY, "options"],
    queryFn: () => api.get<AuditOptions>("/audit-log/options/"),
    staleTime: 60_000,
  });
}

/** Excel of the filtered entries (max 5000). The export itself is audited. */
export function exportAuditLog(filters: AuditFilters): Promise<void> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => value && params.set(key, value));
  const query = params.toString();
  return downloadFile(`/audit-log/export/${query ? `?${query}` : ""}`, "IMSI-bitacora.xlsx");
}

/** Screen where the affected record can be opened, when there is one. */
export function entityLink(entry: AuditEntry, values: Record<string, unknown> | null): string | null {
  switch (entry.entity_type) {
    case "Quotation":
      return `/cotizaciones/${entry.entity_id}`;
    case "WorkOrder":
      return `/ordenes-trabajo/${entry.entity_id}`;
    case "Customer":
      return typeof values?.tax_id === "string" ? `/clientes/${values.tax_id}` : "/clientes";
    case "Product":
      return "/catalogo";
    case "User":
      return "/cuentas";
    case "ExportBatch":
      return "/exportacion-odoo";
    case "BackupFile":
    case "RestoreProcess":
      return "/respaldos";
    case "PriceImportBatch":
    case "HistoricalPriceSample":
      return "/historial-precios";
    default:
      return null;
  }
}
