# IMSI design system

Every screen of IMSI is built from the tokens and components below. A screen never invents its own
color, size, spacing or animation: if something is missing, it is added here first and then used.

- **Tokens and component classes:** [`frontend/src/index.css`](../../frontend/src/index.css)
- **React components:** [`frontend/src/shared/ui/`](../../frontend/src/shared/ui/)
- **Living reference:** `npm run dev` in `frontend/`, then open
  `http://localhost:5173/design-system.html` (development only, not in the production build). It
  renders the real components with synthetic data.

The user interface is in Spanish; this guide, like the code, is in English.

## Principles

1. **One meaning, one look.** A color, an icon or a size always means the same thing in every
   screen (Nielsen #4).
2. **Words first.** Icons and colors repeat what the text says, never replace it (WCAG 1.4.1,
   Nielsen #6).
3. **The system says what it is doing.** Spinners while working, a confirmation when done, and
   errors next to what must be fixed (Nielsen #1, #9).
4. **Accessible by default.** WCAG 2.1 AA: contrast of at least 4.5:1 for text, visible focus,
   labels on every control, keyboard for everything (NFR-03-03).
5. **Calm motion.** Short, purposeful animations that stop with `prefers-reduced-motion`.

## Color

Semantic tokens defined in `@theme` (Tailwind 4). Use the token, never the raw palette (`red-`,
`green-`, `amber-`, `sky-`, `rose-`).

| Token | Meaning | Typical use |
|---|---|---|
| `brand` | Industrias Escolares (red `#c52d36`) | The main action of each area (primary button), the company name, the login panel, the favicon. Used sparingly so it keeps its strength |
| `accent` | Secondary color (steel blue `#305c84`) | Navigation and the rest of the interaction: links, link buttons, selected menu item and tab, current step, focus ring, checkboxes, text selection |
| `danger` | Error, failure, overdue, destructive | Error messages, "Desactivar", "Anular", "Eliminar" (outlined), urgent counts |
| `success` | Done, valid, active | "Conciliada", "Íntegro", confirmations |
| `warning` | Pending, needs attention | "Pendiente de revisión", warnings before an action |
| `info` | In progress, informative | "Modificada", "Registrada en Odoo", notes |
| `slate` | Neutral | Text, borders, backgrounds, "Rechazada", "Inactivo" |

Text on white: `slate-900` main, `slate-700` / `slate-600` secondary, `slate-500` minimum (hints).
`slate-400` and lighter only for disabled or decorative elements. `brand` and `danger` are
different reds (`#c52d36` and red 700) and danger is always accompanied by an icon or words.

The tones come from the original Workshop 2 mockups: red `#c52d36` (brand), steel blue `#305c84`
(accent and info, with `#e1eaf3` / `#d5e1eb` backgrounds), green `#24725d` on `#eaf5ef` (success) and
amber `#8a621a` on `#fff6e5` (warning). Every text pair used was measured: the lowest is 4.55:1
(`slate-500` on `slate-50`); red on its light background is 4.82:1 and the blue links 7.0:1.

## Typography

The system font of each computer (Segoe UI on Windows, San Francisco on the company's Mac); nothing
is downloaded, so the Content-Security-Policy stays strict.

| Role | Class | Size |
|---|---|---|
| Page title | `page-title` | 24 px semibold |
| Section title | `section-title` | 16 px semibold |
| Body, tables, forms | default (`text-sm`) | 14 px |
| Labels | `field-label` | 14 px medium, `slate-700` |
| Hints, metadata | `text-xs text-slate-600` | 12 px |
| Document numbers, codes | `font-mono text-xs` | 12 px monospace |

## Spacing, sizes and radii

4 px grid (Tailwind's spacing scale). Fixed sizes make rows line up:

| Element | Size |
|---|---|
| Inputs and selects (`field`) | 40 px high |
| Buttons `md` / `sm` | 40 px / 32 px high |
| Tabs (`tab`) | 40 px high |
| Controls and buttons radius | `--radius-control` 8 px |
| Cards, dialogs, toasts radius | `--radius-card` 12 px |
| Card padding | 20 px (`card-body`); filter bar 16 px |
| Gap between filters | 16 px; page header bottom margin 24 px |

## Motion

| Token | Value | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(0.16, 1, 0.3, 1)` | Everything that appears |
| `--ease-in` | `cubic-bezier(0.4, 0, 1, 1)` | Everything that leaves |
| `--duration-fast` | 120 ms | Hover, press, color changes |
| `--duration-exit` | 160 ms | Dialogs and toasts leaving |
| `--duration-base` | 200 ms | Fades |
| `--duration-slow` | 320 ms | Entrances (page, dialog, toast, drawer) |

Animations: `animate-enter` (page and tab panels rise 8 px and fade in), dialogs scale from 97 %
and fade (native `<dialog>` with `@starting-style` and `allow-discrete`, so they also animate when
closing), toasts slide in and out, the mobile menu slides from the left, buttons shrink to 97 %
when pressed. All of it is disabled with `prefers-reduced-motion`.

## Layout classes (`index.css`)

| Class | What it is |
|---|---|
| `page-header`, `page-eyebrow`, `page-title`, `page-description` | Top of every screen: breadcrumb (with links), title, one-line description, actions on the right |
| `card`, `card-body` | White surface with border, 12 px radius and a light shadow |
| `section-title` | Title inside a card |
| `filter-bar`, `field-label`, `filter-actions` | Filters of a list: a wrapping row (fields at least 10 rem, sharing the width), visible label above each control, buttons of fixed size aligned with the controls and never outside the card |
| `field` | Every input, select and textarea. Its focus ring is a **solid** 2 px `accent-600` ring (danger when invalid): a translucent ring looked softer but measured 1.3:1, below the 3:1 that WCAG asks for a focus indicator (checked by `e2e/tests/keyboard.spec.ts`) |
| `table-wrap`, `table-head`, `table-row` | Tables: card container, small uppercase header, row highlight on hover |
| `tab` | Tabs (`role="tab"` + `aria-selected`) |

## Components (`shared/ui`)

| Component | Notes |
|---|---|
| `Button` | Variants `primary` (one per area), `secondary`, `danger` (outlined), `ghost`, `link`; sizes `md`/`sm`; `icon`, `iconEnd` (moving forward), `loading`, `shortcut` |
| `Modal` | Title, optional description, "Cerrar" (X), Esc and click outside close it; `dismissible={false}` while an action runs; sizes `sm`–`xl`; content is created again on every opening |
| `ConfirmDialog`, `ReasonDialog` | Confirmation before high-impact actions; `successMessage` shows a toast |
| `Alert` | Tones `info`, `success`, `warning`, `danger` with icon; danger is announced at once |
| `FieldError`, `TextField` | Error with icon, linked to the field with `aria-describedby`; the error replaces the hint |
| `Badge` | Status label with a dot (tones `neutral`, `brand`, `accent`, `info`, `success`, `warning`, `danger`); status maps are `*_TONES` in each `api.ts`. `neutral` (finished or without effect: Anulada, Rechazada, Inactivo) is white with a hollow dot, every other tone is filled with a solid dot, so no two statuses of one list look alike |
| `Loading` | Spinner + text, announced to screen readers |
| `SuggestInput` | Text filter with live suggestions (ARIA combobox): 250 ms after typing it asks the list's own endpoint (`listSuggestions` in `shared/api/suggestions.ts`) and shows up to 8 distinct values that contain the text; arrows, Enter, Esc, click. Picking only fills the field, "Buscar" still applies it |
| `Icon` | Inline SVG (no icon package). The same action always uses the same icon (see the table below) |
| `showToast()` / `Toaster` | Short confirmation after an action; errors stay where they happened |

### Icons per action

| Icon | Actions |
|---|---|
| `plus` | Nuevo, Agregar |
| `pencil` | Editar, Revisar, Ver o editar |
| `eye` | Ver, Ver ficha |
| `save` | Guardar, Guardar cambios |
| `trash` | Eliminar |
| `ban` | Desactivar, Anular |
| `check-circle` | Activar, Reactivar, Marcar como Conciliada |
| `check` | Aprobar, Confirmar, Elegir |
| `x-circle` | Rechazar, Descartar, Cancelar restauración |
| `search` / `undo` | Buscar / Limpiar, Restaurar |
| `download` / `upload` | Descargar / Importar |
| `file-spreadsheet` | Exportar a Excel, Generar archivo para Odoo |
| `file-plus` | Generar O.T. |
| `user-plus` | Crear cuenta, Registrar cliente |
| `key` / `unlock` | Contraseña / Desbloquear |
| `shield-check` | Verificar |
| `database` | Respaldar ahora |
| `link` / `unlink` | Vincular / Desvincular |
| `mail` / `sparkles` | Enviar por correo / Propuesta con IA |
| `arrow-left`, `arrow-right`, `chevron-left`, `chevron-right` | Volver, Continuar, Anterior, Siguiente |

## Keyboard shortcuts (`app/shortcuts.ts`)

They never fire while typing, with a dialog open or with Ctrl/Alt/Cmd. Each one also has a visible
button; the list opens with `?` or "Atajos de teclado" in the menu.

| Keys | Action |
|---|---|
| `?` | List of shortcuts |
| `/` | Go to the search (first filter) of the screen |
| `N` | New record: the button with `shortcut="new"` (producto, cliente, cuenta, O.T.) |
| `[` / `]` | Previous / next page (`shortcut="prev-page"` / `"next-page"`; also the weekly report) |
| `G` then `I`, `A`, `C`, `T`, `O`, `E`, `H`, `R`, `B`, `U` | Inicio, Catálogo, Clientes, Cotizaciones, Órdenes de trabajo, Exportación, Historial de precios, Respaldos, Bitácora, Cuentas |
| `Esc` | Close a dialog |

## Behaviour that every list follows

- Filters, page and tab are kept with `useRememberedState` when the user opens a detail and comes
  back; they are forgotten when the session ends (shared PC) and never written to browser storage.
- Visible labels on every filter (no placeholder-only fields), and every text filter suggests the
  existing values while typing (`SuggestInput`; not the free-text search of the activity log).
- "Buscar" applies, "Limpiar" resets, the result count and "Página N de M" are always shown, and an
  empty list says why it is empty.

## Adding something new

1. Look for an existing token, class or component first (the living reference shows them all).
2. If something is really missing, add it to `index.css` or `shared/ui`, document it here and show
   it in `src/dev/DesignSystemPage.tsx`.
3. Check contrast (≥ 4.5:1 for text, ≥ 3:1 for icons and borders) and keyboard use.
