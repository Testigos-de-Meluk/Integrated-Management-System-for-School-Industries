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
2. **Words first, and few of them.** Icons and colors repeat what the text says, never replace it
   (WCAG 1.4.1, Nielsen #6); text that repeats the screen is removed (Nielsen #8).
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
| `accent` | Secondary color (blue `#1f6fbf`, the mockup steel blue `#305c84` brightened) | Navigation and the rest of the interaction: links, link buttons, selected menu item and tab, current step, focus ring, checkboxes, text selection |
| `danger` | Error, failure, overdue, destructive | Error messages, "Desactivar", "Anular", "Eliminar" (outlined), urgent counts |
| `success` | Done, valid, active | "Conciliada", "Íntegro", confirmations |
| `warning` | Pending, needs attention | "Pendiente de revisión", warnings before an action |
| `info` | In progress, informative | "Modificada", "Registrada en Odoo", notes |
| `slate` | Neutral | Text, borders, backgrounds, "Rechazada", "Inactivo" |

Text on white: `slate-900` main, `slate-700` / `slate-600` secondary, `slate-500` minimum (hints).
`slate-400` and lighter only for disabled or decorative elements. `brand` and `danger` are
different reds (`#c52d36` and red 700) and danger is always accompanied by an icon or words.

The tones come from the original Workshop 2 mockups: red `#c52d36` (brand), steel blue `#305c84`
(accent and info), green `#24725d` on `#eaf5ef` (success) and amber `#8a621a` on `#fff6e5` (warning).
The steel blue was **brightened to `#1f6fbf`** (December 2026): against the black body text it gave
only 2.5:1, so a link that is not underlined could not be told apart; WCAG technique G183 asks 3:1,
and `#1f6fbf` gives 3.5:1 while keeping 5.1:1 on white. Every text pair used was measured: the
lowest is 4.55:1 (`slate-500` on `slate-50`); red on its light background is 4.82:1, blue text on
`accent-50` 4.7:1.

## Typography

The system font of each computer (Segoe UI on Windows, San Francisco on the company's Mac); nothing
is downloaded, so the Content-Security-Policy stays strict.

**Type scale: IBM Carbon, productive set** (base 14 px, made for work applications with dense data,
such as IMSI) [1]. Tokens `--text-*` of `frontend/src/index.css`, each with its line height;
changing one changes every text of that size.

| Token | Size / line height | Used for |
|---|---|---|
| `text-xs` | 12 / 16 px | Secondary data only: badges, table headers, codes, dates, hints |
| `text-sm` | 14 / 20 px | Body, tables, forms, buttons (the base). Text to read (descriptions, dialogs, alerts) uses `leading-normal` = 1.5 (21 px) |
| `text-base` | 16 / 24 px | Section titles (`section-title`) |
| `text-lg` | 20 / 28 px | Subtitles, dialog titles, the company name |
| `text-2xl` | 24 / 32 px | Page titles (`page-title`) |
| `text-3xl` | 28 / 36 px | Figures of the home cards |

`text-xl` is switched off (18 and 30 px are not in the scale). Labels use `field-label` (14 px
medium, `slate-700`); codes and document numbers `font-mono text-xs`.

Why these sizes:

- **Legibility (ISO 9241-303).** Character height is measured as a visual angle; 16 to 20 minutes of
  arc is the comfortable range cited for screen work [2]. On the 15.6-inch, 1366 × 768 laptop of
  NFR-03-01 seen from about 50 cm, 14 px gives about 17′ (inside the range) and 12 px about 14.6′
  (below it): that is why 12 px is the minimum and never used for text to read. (Our computation
  from typical geometry; the standard itself is not public.)
- **Line height (WCAG).** Text to read has a line height of 1.5 (SC 1.4.8, AAA) [3], and every text
  must keep working when the person raises line height to 1.5, paragraph spacing to 2 × size,
  letter spacing to 0.12 × and word spacing to 0.16 × (SC 1.4.12, AA) [4]: no fixed heights that
  cut text.

## Spacing, sizes and radii

**8 px grid with 4 px half steps** (Material Design: components on 8, type and small details on
4 [5]; IBM Carbon spacing scale [1]). One token, `--spacing` = 4 px (`frontend/src/index.css`), that
every margin, padding, gap, width and height multiplies (`p-4` = 4 × 4 px). Changing it makes the
whole system tighter or looser; to change one kind of element, edit its class in the same file
(`card-body`, `filter-bar`, `table-row`…).

**Allowed steps:** 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96 px (`1`, `2`, `3`, `4`, `6`, `8`, `10`,
`12`, `16`, `20`, `24`), plus 2 px (`0.5`) only for hairlines. Not allowed: 6, 10, 20, 28, 44 px
(`1.5`, `2.5`, `5`, `7`, `11`). Element sizes (panel widths, maximum widths) are not spacing.

| Element | Size |
|---|---|
| Inputs and selects (`field`) | 40 px high |
| Buttons `md` / `sm` | 40 px / 32 px high |
| Tabs (`tab`) | 40 px high |
| Gap between a label and its control | 8 px |
| Controls and buttons radius | `--radius-control` 8 px |
| Cards, dialogs, toasts radius | `--radius-card` 12 px |
| Card padding | 24 px (`card-body`); filter bar 16 px |
| Gap between filters | 16 px; page header bottom margin 24 px |

Sources: [1] [IBM Carbon, typography](https://carbondesignsystem.com/elements/typography/overview/)
and [type sets](https://carbondesignsystem.com/elements/typography/type-sets/); [2] [Ophthalmic &
Physiological Optics, on ISO 9241-303 character size](https://link.springer.com/10.1111/opo.13170);
[3] [WCAG 1.4.8](https://www.w3.org/WAI/WCAG21/Understanding/visual-presentation); [4] [WCAG
1.4.12](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing); [5] [Material Design, metrics and
keylines](https://m1.material.io/layout/metrics-keylines.html).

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
| `Button` | Variants `primary` (one per area), `secondary`, `danger` (outlined), `ghost`, `link`; sizes `md`/`sm`; `icon`, `iconEnd` (only the main action and downloads, see below), `loading`, `shortcut` |
| `Modal` | Title, optional description, "Cerrar" (X), Esc and click outside close it; `dismissible={false}` while an action runs; sizes `sm`–`xl`; content is created again on every opening |
| `ConfirmDialog`, `ReasonDialog` | Confirmation before high-impact actions; `successMessage` shows a toast |
| `Alert` | Tones `info`, `success`, `warning`, `danger` with icon; danger is announced at once |
| `FieldError`, `TextField` | Error with icon, linked to the field with `aria-describedby`; the error replaces the hint |
| `Badge` | Status label with a dot (tones `neutral`, `brand`, `accent`, `info`, `success`, `warning`, `danger`); status maps are `*_TONES` in each `api.ts`. `neutral` (finished or without effect: Anulada, Rechazada, Inactivo) is white with a hollow dot, every other tone is filled with a solid dot, so no two statuses of one list look alike |
| `Loading` | Spinner + text, announced to screen readers |
| `SuggestInput` | Text filter with live suggestions (ARIA combobox): 250 ms after typing it asks the list's own endpoint (`listSuggestions` in `shared/api/suggestions.ts`) and shows up to 8 distinct values that contain the text; arrows, Enter, Esc, click. Picking only fills the field, "Buscar" still applies it |
| `Icon` | Inline SVG (no icon package). The same action always uses the same icon (see the table below) |
| `showToast()` / `Toaster` | Short confirmation after an action; errors stay where they happened |

### Buttons: text, icon or both (December 2026)

Few icons, so that the ones left point at what matters (NN/g: almost no icon is universal, so an
icon needs a visible label; SAP Fiori and Apple: text for most actions). Rule:

| Kind | When | Examples |
|---|---|---|
| **Text only** (the default) | Almost everything: save, cancel, confirm, search, clear, pages and every row action | Guardar cambios, Cancelar, Buscar, Limpiar, Editar, Desactivar, Ver ficha, Anterior |
| **Icon + text** | Only the **main action of each screen** (at most one or two) and downloads | Nuevo producto (`plus`), Registrar cliente / Nueva cuenta (`user-plus`), Generar O.T. (`file-plus`), Respaldar ahora (`database`), Importar chat (`upload`), Generar archivo para Odoo / Exportar a Excel (`file-spreadsheet`), Descargar… (`download`) |
| **Icon only** (with `aria-label` and a tooltip) | Only universal gestures in tight places | Close (`close`), menu (`menu`), show password (eye), the row menu (⋮) and **Descargar inside a table row** (the download arrow is universal and rows are narrow) |
| **Never icon only** | Destructive or irreversible actions | Anular, Rechazar, Eliminar, Desactivar: words, `danger` style and a confirmation |

Links inside tables and "Volver" links carry no icon. Tabs carry no icon.

**Row actions** are buttons, small (`sm`) and secondary; Desactivar is `danger`. A row action that
opens another page ("Ver ficha", "Revisar") stays a link (keyboard, screen readers, open in a new
tab) but looks like a button: `buttonClass()` of `shared/ui/buttonStyles.ts`. The actions column has
no visible title (`<span className="sr-only">Acciones</span>` in its `<th>`).

**Row menu (⋮, `Menu`)** for secondary or risky actions, so they are not one click away from the safe
ones (Nielsen #5): today Respaldos (Verificar integridad ahora, then Restaurar… after a separator).
A risky item opens a dialog that says what will happen before anything starts. Disabled items say
why (`hint`).

### Messages

1. **A text stays only if it changes what the person will do**: an irreversible consequence or a
   fact that is not shown anywhere else. A sentence that repeats what the screen shows is removed.
2. **Help goes where the decision is**, not above the page: "they will no longer be editable" is
   in the export confirmation, not under the title of the queue (Nielsen #5, #10).
3. **Errors explain themselves when they happen** (session rules, locks), not in advance.
4. **No slogans, greetings or exclamation marks** in the internal system. The internal system
   speaks of **usted**; the public quotation portal speaks of **tú**.
5. **Coloured boxes (`Alert`) only for warnings and errors** that need attention; confirmations are
   a short `showToast()` and are not repeated on the screen.
6. **No breadcrumb on list pages** (the menu already says where you are); detail pages keep it to
   go back (Clientes / Colegio X).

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

## Home dashboard

Stephen Few's rules for dashboards (*Information Dashboard Design*: read at a glance, highlight
exceptions, no decorative ink) and Shneiderman's "overview first, zoom and filter, details on
demand" (the cards are the overview; each one opens its list).

- **Color only what needs attention.** A card at 0 is quiet (grey figure, "Al día"); with pending
  work it shows a blue mark on its left edge; late work turns it red.
- **Order flow** (US 1.26.2): one step per stage joined by drawn arrows (never arrows in the text).
  Grey at 0, blue with work, amber the stage where most work waits (the bottleneck). The first step
  counts what came in during the last 7 days, so it is never the bottleneck.
- One row of five operational cards; the last backup is a line of its own under them (technical
  state, apart from the day's work).
- Recent activity grouped by day (Hoy, Ayer, date); the server status (a green or red dot, its
  parts below) is for the Superadministrador.

## Where things open

- **A detail to read** (an activity log entry) opens in a dialog (`Modal`): the list keeps its place.
- **A critical step** (restoring a backup) is a blocking dialog; when it runs in the background
  and the dialog is closed, a banner offers "Continuar restauración".
- **A work table** (reviewing WhatsApp samples) is a page of its own with its breadcrumb
  (Historial de precios / archivo), like a quotation or a work order.
- **Choosing a record while typing** uses `SearchPicker` (`shared/ui`), the base of
  `CustomerPicker` (NIT, document or name: linking a customer to a quotation, generating or
  editing an O.T.) and `ProductPicker` (name or code: quotation review, O.T., WhatsApp review). It
  behaves like the filters' suggestions: results from the first character, arrows, Enter (alone
  it takes the only match), Esc. Its list sits in the page flow, never floating, so no dialog or
  scrolling table cuts it. Inactive records are listed but cannot be chosen. Never ask the user
  to type a full identifier and press "Buscar".
- **Approving needs every final price**: the button stays disabled and says what is missing, so
  a formal quotation never goes out incomplete. "Rechazar" is neutral; its dialog carries the red.
- Every detail page (quotation, O.T., customer profile, WhatsApp review, weekly report) starts with `BackButton`
  ("← Volver a …"): it returns to where the user came from, or to the list when opened directly.
  The arrow is the one icon allowed on a secondary button.
- The menu is grouped (Operación, Datos maestros, Sistema) with dark bold headers over indented
  links; who is signed in and "Cerrar sesión" are at its foot, so wide screens have no top bar.
- Badges: `neutral` (closed: Anulada, Rechazada, Inactivo) is light grey with a grey dot; `strong`
  (filled dark) marks the top of a ranked set, today only Superadministrador (Administrador is
  `accent`, Operador `neutral`).
- The login help line gives the support email (`shared/support.ts`).
- The second login step sends the code at its sixth digit.

## Behaviour that every list follows

- Filters, page and tab are kept with `useRememberedState` when the user opens a detail and comes
  back; they are forgotten when the session ends (shared PC) and never written to browser storage.
- Visible labels on every filter (no placeholder-only fields), and every text filter suggests the
  existing values while typing (`SuggestInput`; not the free-text search of the activity log).
- "Buscar" applies (a **secondary** button: the screen's one primary action is its main task, such as
  "Respaldar ahora" or "Nuevo producto"), "Limpiar" resets (`ghost`, the quietest), the result count
  and "Página N de M" are always shown, and an empty list says why it is empty. Filters apply only
  with "Buscar", in every list (not on change): the same behaviour everywhere (Nielsen #4).
- Filters use the same units the table shows (backup sizes in KB, converted for the API).
- A technical identifier that repeats what the row already says (a backup's file name) goes in the
  tooltip of its cell and in an `sr-only` span for screen readers, not as a third visible line.
- Numeric columns (amounts, sizes, counts) are right-aligned with `tabular-nums`, so the figures
  line up; file sizes use `formatFileSize()` (6 KB, not 0,006 MB).
- **At most one visible action per row**; secondary or risky ones (Desactivar, Cambiar contraseña,
  Desbloquear, Restaurar…) go in the row menu ⋮. Today: Catálogo, Cuentas, Respaldos.
- **Page buttons only with more than one page**: the count ("Mostrando 1–4 de 4") always stays.
- **Dates in tables are short** (`formatDateShort`: "7 dic 2026"); running text keeps the long
  form ("Válida hasta el 28 de diciembre de 2026").
- The filter bar is a grid of equal columns (at least 12rem): no filter stretches across a row.
- **Activity texts read like people write**: internal processes have names ("Control de
  sesiones", "Respaldo programado"), the entity is not repeated when the action already names it
  (`entityAfterAction`), and closed sessions say why. Labels live in
  `shared_kernel/domain/audit_labels.py`.

## Adding something new

1. Look for an existing token, class or component first (the living reference shows them all).
2. If something is really missing, add it to `index.css` or `shared/ui`, document it here and show
   it in `src/dev/DesignSystemPage.tsx`.
3. Check contrast (≥ 4.5:1 for text, ≥ 3:1 for icons and borders) and keyboard use.
