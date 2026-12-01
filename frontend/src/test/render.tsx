/** Test helpers: render with the app's providers, and sign a synthetic user in. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";

import { startSession, type CurrentUser, type Permission, type Role } from "@/shared/auth/session";

const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  SUPERADMIN: [
    "USER_MANAGE", "BACKUP_MANAGE", "BACKUP_RESTORE", "CATALOG_VIEW", "CATALOG_EDIT",
    "CUSTOMER_MANAGE", "QUOTATION_MANAGE", "EXPORT_QUEUE_MANAGE", "WORK_ORDER_MANAGE",
    "AUDIT_LOG_VIEW", "PRICE_HISTORY_IMPORT", "REPORT_VIEW",
  ],
  ADMIN: [
    "USER_MANAGE", "BACKUP_MANAGE", "BACKUP_RESTORE", "CATALOG_VIEW", "CATALOG_EDIT",
    "CUSTOMER_MANAGE", "QUOTATION_MANAGE", "EXPORT_QUEUE_MANAGE", "WORK_ORDER_MANAGE",
    "AUDIT_LOG_VIEW", "PRICE_HISTORY_IMPORT", "REPORT_VIEW",
  ],
  // Same matrix as the backend (shared_kernel/domain/security.py).
  OPERATOR: ["CATALOG_VIEW", "CUSTOMER_MANAGE", "EXPORT_QUEUE_MANAGE", "WORK_ORDER_MANAGE"],
};

/** Synthetic user (never real data). */
export function testUser(role: Role = "ADMIN", overrides: Partial<CurrentUser> = {}): CurrentUser {
  return {
    id: "00000000-0000-4000-8000-000000000001",
    full_name: "Ana Prueba Gómez",
    email: "ana.prueba@example.com",
    role,
    permissions: ROLE_PERMISSIONS[role],
    ...overrides,
  };
}

export function signIn(role: Role = "ADMIN", overrides: Partial<CurrentUser> = {}): CurrentUser {
  const user = testUser(role, overrides);
  startSession("test-access-token", user);
  return user;
}

export function newQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
}

/**
 * Renders ``ui`` at ``route`` (matched against ``path``, e.g. "/cotizaciones/:id") with a fresh
 * query cache and a router. Other routes render their path, so navigation can be asserted.
 */
export function renderPage(
  ui: ReactElement,
  { route = "/", path = "*", queryClient = newQueryClient() }: { route?: string; path?: string; queryClient?: QueryClient } = {},
) {
  const user = userEvent.setup();
  const result = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={path} element={ui} />
          {path !== "*" && <Route path="*" element={<LocationProbe />} />}
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { user, queryClient, ...result };
}

function LocationProbe() {
  return <p data-testid="location">{useLocation().pathname}</p>;
}

/** Standard paginated envelope of the API. */
export function page<T>(results: T[], { page = 1, page_size = 20 } = {}) {
  return {
    count: results.length,
    page,
    page_size,
    total_pages: Math.max(1, Math.ceil(results.length / page_size)),
    results,
  };
}
