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

// --- Restore (step 6b) ------------------------------------------------------------------------

export type RestoreStatus =
  | "VERIFYING"
  | "VERIFIED"
  | "VERIFICATION_FAILED"
  | "CONFIRMED"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type RestoreProcess = {
  id: string;
  backup_id: string;
  backup_file_name: string;
  status: RestoreStatus;
  verification_message: string;
  failure_detail: string;
  requested_by_name: string;
  started_at: string;
  verified_at: string | null;
  verification_expires_at: string | null;
  finished_at: string | null;
  with_safety_backup: boolean | null;
  safety_backup_file_name: string;
  can_confirm: boolean;
  can_cancel: boolean;
};

export const RUNNING: RestoreStatus[] = ["VERIFYING", "CONFIRMED"];
const RESTORES = ["backups", "restores"] as const;

/** Latest processes; polls every 2 s while one is verifying or restoring. */
export function useRestores() {
  return useQuery({
    queryKey: RESTORES,
    queryFn: () => api.get<RestoreProcess[]>("/backups/restores/"),
    refetchInterval: (query) =>
      query.state.data?.some((p) => RUNNING.includes(p.status)) ? 2000 : false,
  });
}

function useRestoreMutation<T>(request: (arg: T) => Promise<RestoreProcess>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: request,
    onSettled: () => queryClient.invalidateQueries({ queryKey: RESTORES }),
  });
}

export function useStartRestore() {
  return useRestoreMutation((backupId: string) =>
    api.post<RestoreProcess>("/backups/restores/", { backup_id: backupId }),
  );
}

export function useConfirmRestore() {
  return useRestoreMutation((input: { id: string; confirmation: string; with_safety_backup: boolean }) =>
    api.post<RestoreProcess>(`/backups/restores/${input.id}/confirm/`, {
      confirmation: input.confirmation,
      with_safety_backup: input.with_safety_backup,
    }),
  );
}

export function useCancelRestore() {
  return useRestoreMutation((id: string) => api.post<RestoreProcess>(`/backups/restores/${id}/cancel/`));
}
