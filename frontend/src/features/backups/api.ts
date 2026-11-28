/** Data layer of the backups (/api/backups/): Administrador and Superadministrador. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, downloadFile, type Paginated } from "@/shared/api/http";

export type BackupType = "DAILY" | "WEEKLY" | "MONTHLY";
export type IntegrityStatus = "VALID" | "CORRUPTED" | "NOT_VERIFIED";

export const BACKUP_TYPE_LABELS: Record<BackupType, string> = {
  DAILY: "Diario",
  WEEKLY: "Semanal",
  MONTHLY: "Mensual",
};

export const INTEGRITY_LABELS: Record<IntegrityStatus, string> = {
  VALID: "Íntegro",
  CORRUPTED: "Corrupto",
  NOT_VERIFIED: "Sin verificar",
};

export const INTEGRITY_STYLES: Record<IntegrityStatus, string> = {
  VALID: "bg-green-50 text-green-800",
  CORRUPTED: "bg-red-50 text-red-800",
  NOT_VERIFIED: "bg-slate-100 text-slate-600",
};

export type Backup = {
  id: string;
  file_name: string;
  created_at: string;
  size_mb: number;
  backup_type: BackupType;
  kind: "FULL" | "DIFFERENTIAL";
  base_file_name: string | null;
  integrity_status: IntegrityStatus;
  last_verified_at: string | null;
  created_by_name: string;
};

export type BackupFilters = {
  created_from?: string;
  created_to?: string;
  min_size_mb?: string;
  max_size_mb?: string;
  backup_type?: BackupType | "";
  integrity_status?: IntegrityStatus | "";
};

const KEY = ["backups"] as const;

export function useBackups(filters: BackupFilters, page: number, pageSize = 20) {
  return useQuery({
    queryKey: [...KEY, { ...filters, page }],
    queryFn: () => api.get<Paginated<Backup>>("/backups/", { ...filters, page, page_size: pageSize }),
    placeholderData: keepPreviousData,
  });
}

function useBackupMutation<T>(request: (arg: T) => Promise<Backup>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: request,
    onSettled: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

/** "Respaldar ahora" (US 1.24). */
export function useBackupNow() {
  return useBackupMutation(() => api.post<Backup>("/backups/"));
}

export function useVerifyBackup() {
  return useBackupMutation((id: string) => api.post<Backup>(`/backups/${id}/verify/`));
}

/** The encrypted file, as stored (US 1.12.2). The server verifies it first. */
export function downloadBackup(backup: Pick<Backup, "id" | "file_name">): Promise<void> {
  return downloadFile(`/backups/${backup.id}/file/`, backup.file_name);
}
