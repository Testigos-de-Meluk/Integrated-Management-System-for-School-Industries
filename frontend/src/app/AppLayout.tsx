import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { authApi } from "@/features/auth/api";
import {
  endSession,
  getSessionState,
  hasPermission,
  ROLE_LABELS,
  useSession,
  type Permission,
} from "@/shared/auth/session";
import { Icon } from "@/shared/ui/Icon";

import { GO_TO_KEYS, useKeyboardShortcuts } from "./shortcuts";
import { ShortcutsDialog } from "./ShortcutsDialog";
import { useActivityTracker } from "./useActivityTracker";
import { buttonClass } from "@/shared/ui/buttonStyles";

type NavItem = { to: string; label: string; end?: boolean; permission?: Permission; group: NavGroup };
type NavGroup = "Operación" | "Datos maestros" | "Sistema";

/** The menu in three groups, so the eye finds the area first: daily work, master data, system. */
const NAV_GROUPS: NavGroup[] = ["Operación", "Datos maestros", "Sistema"];
const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Inicio", end: true, group: "Operación" },
  { to: "/cotizaciones", label: "Cotizaciones", permission: "QUOTATION_MANAGE", group: "Operación" },
  { to: "/ordenes-trabajo", label: "Órdenes de trabajo", permission: "WORK_ORDER_MANAGE", group: "Operación" },
  { to: "/exportacion-odoo", label: "Exportación a Odoo", permission: "EXPORT_QUEUE_MANAGE", group: "Operación" },
  { to: "/catalogo", label: "Catálogo", permission: "CATALOG_VIEW", group: "Datos maestros" },
  { to: "/clientes", label: "Clientes", permission: "CUSTOMER_MANAGE", group: "Datos maestros" },
  { to: "/historial-precios", label: "Historial de precios", permission: "PRICE_HISTORY_IMPORT", group: "Datos maestros" },
  { to: "/respaldos", label: "Respaldos", permission: "BACKUP_MANAGE", group: "Sistema" },
  { to: "/bitacora", label: "Bitácora", permission: "AUDIT_LOG_VIEW", group: "Sistema" },
  { to: "/cuentas", label: "Cuentas y permisos", permission: "USER_MANAGE", group: "Sistema" },
];

/** Screens without a menu entry, for the browser tab title. */
const OTHER_TITLES: Record<string, string> = { "/informe-semanal": "Informe semanal" };

/** The browser tab says where the user is (WCAG 2.4.2): "Clientes · IMSI". */
function screenTitle(pathname: string): string {
  if (OTHER_TITLES[pathname]) return OTHER_TITLES[pathname];
  const item = NAV_ITEMS.filter((nav) => (nav.end ? pathname === nav.to : pathname.startsWith(nav.to)))
    .sort((a, b) => b.to.length - a.to.length)[0];
  return item?.label ?? "Página no encontrada";
}

export function AppLayout() {
  const { user } = useSession();
  const { pathname } = useLocation();
  const [loggingOut, setLoggingOut] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const navigate = useNavigate();
  useActivityTracker();

  const items = NAV_ITEMS.filter((item) => !item.permission || hasPermission(user, item.permission));
  const goTo = items.map((item) => ({ key: GO_TO_KEYS[item.to], to: item.to, label: item.label }));
  useKeyboardShortcuts({ goTo, navigate, openHelp: () => setHelpOpen(true) });

  useEffect(() => {
    document.title = `${screenTitle(pathname)} · IMSI`;
    setMenuOpen(false);
  }, [pathname]);

  const logout = async () => {
    setLoggingOut(true);
    try {
      await authApi.logout();
    } catch {
      // Even if the request fails, this tab forgets the session.
    }
    // Another path (inactivity, token reuse) may have closed it with a reason: keep that notice.
    if (getSessionState().status !== "anonymous") endSession(null);
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `relative flex items-center rounded-md py-2 pr-3 pl-5 text-sm transition-colors duration-150 ${
      isActive
        ? "bg-accent-50 font-semibold text-accent-700 before:absolute before:inset-y-1.5 before:-left-4 before:w-1 before:rounded-r before:bg-accent-700"
        : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <a
        href="#contenido"
        className="fixed top-3 left-3 z-50 -translate-y-[200%] rounded-md bg-white px-4 py-2 text-sm font-medium whitespace-nowrap text-accent-700 shadow-lg transition-transform focus:translate-y-0"
      >
        Saltar al contenido
      </a>

      <aside
        id="menu-principal"
        className={`${menuOpen ? "fixed inset-y-0 left-0 z-40 flex animate-drawer-in shadow-xl" : "hidden"} w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-4 md:sticky md:top-0 md:flex md:h-screen md:w-56 md:animate-none md:shadow-none`}
      >
        <div className="mb-4 flex items-start justify-between gap-2">
          <div>
            <p className="text-lg leading-tight font-bold text-brand-700">Industrias Escolares</p>
            <p className="mt-0.5 text-xs tracking-wide text-slate-600 uppercase">Sistema de gestión</p>
          </div>
          <button
            type="button"
            onClick={() => setMenuOpen(false)}
            aria-label="Cerrar menú"
            className="rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 md:hidden"
          >
            <Icon name="close" size={20} />
          </button>
        </div>
        <nav aria-label="Menú principal" className="-mx-1 flex flex-col overflow-y-auto px-1">
          {NAV_GROUPS.map((group) => {
            const inGroup = items.filter((item) => item.group === group);
            if (inGroup.length === 0) return null;
            return (
              <div key={group} className="mb-4 flex flex-col gap-0.5">
                {/* Darker and bolder than the links, with a line, so the three groups read at a glance. */}
                <p className="mb-1 border-b border-slate-200 px-3 pb-1 text-xs font-bold tracking-wider text-slate-900 uppercase">
                  {group}
                </p>
                {inGroup.map((item) => (
                  <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClass}>
                    {item.label}
                  </NavLink>
                ))}
              </div>
            );
          })}
        </nav>
        <button
          type="button"
          onClick={() => setHelpOpen(true)}
          aria-keyshortcuts="?"
          className="mt-auto mb-3 flex items-center justify-between rounded-md px-3 py-2 text-sm text-slate-700 transition-colors hover:bg-slate-100"
        >
          Atajos de teclado
          <kbd>?</kbd>
        </button>
        {/* Who is signed in, at the foot of the menu: no top bar on wide screens (more room for tables). */}
        <div className="border-t border-slate-200 pt-3">
          {user && (
            <div className="mb-2 leading-tight">
              <p className="text-sm font-medium">{user.full_name}</p>
              <p className="text-xs text-slate-600">{ROLE_LABELS[user.role]}</p>
            </div>
          )}
          <p className="mb-2 text-xs text-slate-600">PC compartido: la sesión se cierra tras 15 minutos de inactividad.</p>
          <button type="button" onClick={logout} disabled={loggingOut} className={`${buttonClass("secondary", "sm")} w-full`}>
            Cerrar sesión
          </button>
        </div>
      </aside>
      {menuOpen && (
        <div
          aria-hidden="true"
          onClick={() => setMenuOpen(false)}
          className="fixed inset-0 z-30 animate-fade-in bg-slate-900/40 md:hidden"
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Only on narrow screens, for the menu button; on wide ones the menu is always visible. */}
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur sm:px-6 md:hidden">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-expanded={menuOpen}
            aria-controls="menu-principal"
            className="-ml-1 inline-flex items-center gap-2 rounded-md px-2 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 md:hidden"
          >
            <Icon name="menu" size={20} />
            Menú
          </button>
        </header>
        <main id="contenido" tabIndex={-1} className="flex-1 px-4 py-6 outline-none sm:px-6">
          <div key={pathname} className="animate-enter">
            <Outlet />
          </div>
        </main>
      </div>
      <ShortcutsDialog open={helpOpen} goTo={goTo} onClose={() => setHelpOpen(false)} />
    </div>
  );
}
