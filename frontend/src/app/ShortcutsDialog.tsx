import { Modal } from "@/shared/ui/Modal";

import type { GoTo } from "./shortcuts";

const GENERAL: { keys: string[]; label: string }[] = [
  { keys: ["/"], label: "Ir a la búsqueda de la pantalla" },
  { keys: ["N"], label: "Crear un registro nuevo (producto, cliente, cuenta, O.T.)" },
  { keys: ["["], label: "Página anterior" },
  { keys: ["]"], label: "Página siguiente" },
  { keys: ["Esc"], label: "Cerrar un diálogo" },
  { keys: ["?"], label: "Mostrar esta ayuda" },
];

/** The list of keyboard shortcuts, opened with "?" or from the menu. */
export function ShortcutsDialog({ open, goTo, onClose }: { open: boolean; goTo: GoTo[]; onClose: () => void }) {
  return (
    <Modal
      open={open}
      title="Atajos de teclado"
      description="Funcionan cuando no está escribiendo en un campo. Cada atajo también tiene su botón en pantalla."
      size="lg"
      onClose={onClose}
    >
      <div className="grid gap-6 sm:grid-cols-2">
        <section>
          <h3 className="mb-2 text-xs font-semibold tracking-wide text-slate-600 uppercase">En cualquier pantalla</h3>
          <dl className="divide-y divide-slate-100">
            {GENERAL.map((item) => (
              <div key={item.label} className="flex items-center justify-between gap-4 py-2">
                <dt className="text-sm text-slate-700">{item.label}</dt>
                <dd className="flex gap-1">
                  {item.keys.map((key) => (
                    <kbd key={key}>{key}</kbd>
                  ))}
                </dd>
              </div>
            ))}
          </dl>
        </section>
        <section>
          <h3 className="mb-2 text-xs font-semibold tracking-wide text-slate-600 uppercase">Ir a una sección</h3>
          <dl className="divide-y divide-slate-100">
            {goTo.map((item) => (
              <div key={item.to} className="flex items-center justify-between gap-4 py-2">
                <dt className="text-sm text-slate-700">{item.label}</dt>
                <dd className="flex items-center gap-1 text-xs text-slate-500">
                  <kbd>G</kbd> luego <kbd>{item.key.toUpperCase()}</kbd>
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </Modal>
  );
}
