import { useState, type FormEvent, type ReactNode } from "react";

import { ApiError } from "@/shared/api/http";
import { ROLE_LABELS, useSession, type Role } from "@/shared/auth/session";
import { Button } from "@/shared/ui/Button";
import { Menu } from "@/shared/ui/Menu";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";

import {
  STATUS_LABELS,
  useUserAction,
  useUsers,
  type AccountStatus,
  type UserAccount,
  type UserFilters,
} from "./api";
import { PasswordModal } from "./PasswordModal";
import { UserFormModal } from "./UserFormModal";
import { Badge, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";

// Three clearly different looks: filled dark, light blue, grey.
const ROLE_TONES = { SUPERADMIN: "strong", ADMIN: "accent", OPERATOR: "neutral" } as const;

const PAGE_SIZE = 20;
const EMPTY: UserFilters = { name: "", email: "", job_title: "", role: "", status: "" };
const inputClass =
  "field";
const dateFormat = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

type PendingAction = { user: UserAccount; action: "activate" | "deactivate" | "unlock" };

/** Accounts and permissions (US 1.15 … US 1.23). Administrador and Superadministrador only. */
export function UsersPage() {
  const { user: me } = useSession();
  const [draft, setDraft] = useRememberedState<UserFilters>("users.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<UserFilters>("users.filters", EMPTY);
  const [page, setPage] = useRememberedState("users.page", 1);
  const { data, isPending, isError, error, isFetching } = useUsers(filters, page, PAGE_SIZE);
  const userAction = useUserAction();

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<UserAccount | null>(null);
  const [passwordFor, setPasswordFor] = useState<UserAccount | null>(null);
  const [pending, setPending] = useState<PendingAction | null>(null);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Cuentas y permisos</h1>
        </div>
        <Button shortcut="new" icon="user-plus"
          onClick={() => {
            setEditing(null);
            setFormOpen(true);
          }}
        >
          Crear cuenta
        </Button>
      </div>

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          Nombre
          <SuggestInput source="users.name" value={draft.name}
            suggest={listSuggestions<UserAccount>("/users/", "name", (r) => r.full_name)}
            onValueChange={(value) => setDraft({ ...draft, name: value })} />
        </label>
        <label className="field-label">
          Correo
          <SuggestInput source="users.email" value={draft.email}
            suggest={listSuggestions<UserAccount>("/users/", "email", (r) => r.email)}
            onValueChange={(value) => setDraft({ ...draft, email: value })} />
        </label>
        <label className="field-label">
          Cargo
          <SuggestInput source="users.job_title" value={draft.job_title}
            suggest={listSuggestions<UserAccount>("/users/", "job_title", (r) => r.job_title)}
            onValueChange={(value) => setDraft({ ...draft, job_title: value })} />
        </label>
        <label className="field-label">
          Rol
          <select className={inputClass} value={draft.role}
          onChange={(e) => setDraft({ ...draft, role: e.target.value as Role | "" })}>
          <option value="">Todos los roles</option>
          {(Object.keys(ROLE_LABELS) as Role[]).map((role) => (
            <option key={role} value={role}>{ROLE_LABELS[role]}</option>
          ))}
        </select>
        </label>
        <label className="field-label">
          Estado
          <select className={inputClass} value={draft.status}
          onChange={(e) => setDraft({ ...draft, status: e.target.value as AccountStatus | "" })}>
          <option value="">Todos los estados</option>
          <option value="ACTIVE">Activo</option>
          <option value="INACTIVE">Inactivo</option>
        </select>
        </label>
        <div className="filter-actions">
          <Button type="submit" variant="secondary">Buscar</Button>
          <Button variant="ghost" onClick={() => { setDraft(EMPTY); setFilters(EMPTY); setPage(1); }}>
            Limpiar
          </Button>
        </div>
      </form>

      <div className="table-wrap">
        <table className="w-full min-w-[860px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Nombre / correo</th>
              <th scope="col" className="px-4 py-3">Cargo</th>
              <th scope="col" className="px-4 py-3">Rol</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              <th scope="col" className="px-4 py-3">Último acceso</th>
              <th scope="col" className="px-4 py-3 text-right"><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Message><Loading>Cargando cuentas…</Loading></Message>
            ) : isError ? (
              <Message tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar las cuentas."}
              </Message>
            ) : data.results.length === 0 ? (
              <Message>No se encontraron cuentas con los filtros aplicados.</Message>
            ) : (
              data.results.map((account) => {
                const isMe = account.id === me?.id;
                return (
                  <tr key={account.id} className="table-row align-top">
                    <td className="px-4 py-3">
                      <p className="font-medium">
                        {account.full_name} {isMe && <span className="text-xs text-slate-500">(usted)</span>}
                      </p>
                      <p className="text-xs text-slate-500">{account.email}</p>
                    </td>
                    <td className="px-4 py-3">{account.job_title}</td>
                    <td className="px-4 py-3">
                      {/* Privilege at a glance, with the existing tones (no new colors). */}
                      <Badge tone={ROLE_TONES[account.role]}>{ROLE_LABELS[account.role]}</Badge>
                    </td>
                    <td className="space-y-1 px-4 py-3">
                      <Badge tone={account.status === "ACTIVE" ? "success" : "neutral"} className="mr-1">
                        {STATUS_LABELS[account.status]}
                      </Badge>
                      {account.is_locked && <Badge tone="warning">Bloqueada</Badge>}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {account.last_access_at
                        ? dateFormat.format(new Date(account.last_access_at))
                        : "Sin ingresos registrados"}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {/* One visible action per row; the rest, and the risky ones, in the row menu. */}
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="secondary" onClick={() => { setEditing(account); setFormOpen(true); }}>
                          Editar
                        </Button>
                        <Menu
                          label={`Más acciones de ${account.email}`}
                          items={[
                            { label: "Cambiar contraseña", onSelect: () => setPasswordFor(account) },
                            ...(account.is_locked
                              ? [{ label: "Desbloquear", onSelect: () => setPending({ user: account, action: "unlock" }) }]
                              : []),
                            "separator" as const,
                            account.status === "ACTIVE"
                              ? {
                                  label: "Desactivar…",
                                  danger: true,
                                  disabled: isMe,
                                  hint: isMe ? "No puede desactivar su propia cuenta" : undefined,
                                  onSelect: () => setPending({ user: account, action: "deactivate" }),
                                }
                              : { label: "Reactivar…", onSelect: () => setPending({ user: account, action: "activate" }) },
                          ]}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {data && data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>
            Mostrando {(data.page - 1) * data.page_size + 1}–
            {Math.min(data.page * data.page_size, data.count)} de {data.count} cuentas
          </span>
          {data.total_pages > 1 && (
            <div className="flex items-center gap-2">
              <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {data.page} de {data.total_pages}</span>
              <Button shortcut="next-page" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          )}
        </div>
      )}

      <UserFormModal open={formOpen} user={editing} currentUserId={me?.id} onClose={() => setFormOpen(false)} />
      <PasswordModal user={passwordFor} onClose={() => setPasswordFor(null)} />
      <ConfirmDialog
        open={pending !== null}
        title={
          pending?.action === "deactivate"
            ? "Desactivar cuenta"
            : pending?.action === "activate"
              ? "Reactivar cuenta"
              : "Desbloquear cuenta"
        }
        confirmLabel={
          pending?.action === "deactivate" ? "Desactivar" : pending?.action === "activate" ? "Reactivar" : "Desbloquear"
        }
        danger={pending?.action === "deactivate"}
        successMessage={
          pending?.action === "deactivate"
            ? "Cuenta desactivada."
            : pending?.action === "activate"
              ? "Cuenta reactivada."
              : "Cuenta desbloqueada."
        }
        onConfirm={() => userAction.mutateAsync({ id: pending!.user.id, action: pending!.action })}
        onClose={() => setPending(null)}
      >
        {pending?.action === "deactivate" &&
          `¿Desactivar la cuenta de ${pending.user.full_name}? Se cerrarán sus sesiones y no podrá ingresar. Sus registros se conservan.`}
        {pending?.action === "activate" &&
          `¿Reactivar la cuenta de ${pending.user.full_name}? Podrá ingresar de nuevo con su rol actual.`}
        {pending?.action === "unlock" &&
          `¿Desbloquear la cuenta de ${pending.user.full_name}? Podrá intentar ingresar de inmediato.`}
      </ConfirmDialog>
    </div>
  );
}

function Message({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={6} className={`px-4 py-10 text-center ${tone === "error" ? "text-danger-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
