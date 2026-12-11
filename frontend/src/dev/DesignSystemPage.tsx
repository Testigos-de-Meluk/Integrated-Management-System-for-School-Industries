import { useState, type ReactNode } from "react";

import { Button } from "@/shared/ui/Button";
import { Alert, Badge, FieldError, Loading, type Tone } from "@/shared/ui/Feedback";
import { Icon, type IconName } from "@/shared/ui/Icon";
import { Modal } from "@/shared/ui/Modal";
import { TextField } from "@/shared/ui/TextField";
import { SuggestInput } from "@/shared/ui/SuggestInput";
import { showToast } from "@/shared/ui/toast";
import { Toaster } from "@/shared/ui/Toaster";

/**
 * Living reference of the design system (docs/design-system/README.md), only in development:
 * npm run dev → http://localhost:5173/design-system.html. Every piece here is the real component,
 * so what is seen here is what the screens get. Synthetic data only.
 */
const SCALES: { name: string; steps: string[] }[] = [
  { name: "brand", steps: ["bg-brand-50", "bg-brand-100", "bg-brand-300", "bg-brand-600", "bg-brand-700", "bg-brand-800", "bg-brand-900"] },
  { name: "accent", steps: ["bg-accent-50", "bg-accent-100", "bg-accent-300", "bg-accent-600", "bg-accent-700", "bg-accent-800", "bg-accent-900"] },
  { name: "danger", steps: ["bg-danger-50", "bg-danger-100", "bg-danger-300", "bg-danger-600", "bg-danger-700", "bg-danger-800", "bg-danger-900"] },
  { name: "success", steps: ["bg-success-50", "bg-success-100", "bg-success-200", "bg-success-600", "bg-success-700", "bg-success-800", "bg-success-900"] },
  { name: "warning", steps: ["bg-warning-50", "bg-warning-100", "bg-warning-200", "bg-warning-600", "bg-warning-700", "bg-warning-800", "bg-warning-900"] },
  { name: "info", steps: ["bg-info-50", "bg-info-100", "bg-info-200", "bg-info-600", "bg-info-700", "bg-info-800", "bg-info-900"] },
  { name: "slate", steps: ["bg-slate-50", "bg-slate-100", "bg-slate-300", "bg-slate-500", "bg-slate-600", "bg-slate-700", "bg-slate-900"] },
];

const ICONS: { name: IconName; action: string }[] = [
  { name: "plus", action: "Nuevo" }, { name: "pencil", action: "Editar" }, { name: "eye", action: "Ver" },
  { name: "save", action: "Guardar" }, { name: "trash", action: "Eliminar" }, { name: "ban", action: "Desactivar / Anular" },
  { name: "check-circle", action: "Activar / Conciliar" }, { name: "check", action: "Aprobar / Confirmar" },
  { name: "x-circle", action: "Rechazar / Descartar" }, { name: "search", action: "Buscar" }, { name: "undo", action: "Limpiar / Restaurar" },
  { name: "download", action: "Descargar" }, { name: "upload", action: "Importar" }, { name: "file-spreadsheet", action: "Exportar a Excel / Odoo" },
  { name: "file-plus", action: "Generar O.T." }, { name: "user-plus", action: "Crear cuenta / cliente" }, { name: "key", action: "Contraseña" },
  { name: "unlock", action: "Desbloquear" }, { name: "shield-check", action: "Verificar" }, { name: "database", action: "Respaldar" },
  { name: "link", action: "Vincular" }, { name: "unlink", action: "Desvincular" }, { name: "mail", action: "Enviar por correo" },
  { name: "sparkles", action: "Propuesta con IA" }, { name: "history", action: "Historial / lotes" }, { name: "refresh", action: "Cambiar / actualizar" },
];

/** Synthetic names, for the suggestions example only. */
const NAMES = ["Ana Prueba Gómez", "Andrés Ejemplo", "Luis Operador", "Laura Demo", "Colegio Ejemplo", "Institución Prueba"];
const suggestNames = async (text: string) =>
  NAMES.filter((name) => name.toLocaleLowerCase("es").includes(text.toLocaleLowerCase("es")));

const TONES: Tone[] = ["neutral", "brand", "accent", "info", "success", "warning", "danger"];

function Section({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="card card-body space-y-4">
      <div>
        <h2 className="section-title">{title}</h2>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
      </div>
      {children}
    </section>
  );
}

export function DesignSystemPage() {
  const [modal, setModal] = useState(false);
  const [loading, setLoading] = useState(false);
  const [name, setName] = useState("");

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="page-header block">
        <p className="page-eyebrow">IMSI · Industrias Escolares</p>
        <h1 className="page-title">Sistema de diseño</h1>
        <p className="page-description">
          Tokens y componentes con los que se construye cada pantalla. Guía completa en docs/design-system/README.md.
        </p>
      </div>

      <Section title="Color" description="Rojo de marca para la acción principal; azul secundario para navegación, enlaces y foco. Todos los pares de texto cumplen WCAG AA (4,5:1).">
        <div className="space-y-2">
          {SCALES.map((scale) => (
            <div key={scale.name} className="flex items-center gap-3">
              <span className="w-20 font-mono text-xs text-slate-600">{scale.name}</span>
              <div className="flex flex-1 overflow-hidden rounded-(--radius-control) ring-1 ring-slate-200">
                {scale.steps.map((step) => (
                  <div key={step} title={step} className={`h-10 flex-1 ${step}`} />
                ))}
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Section title="Tipografía" description="Fuente del sistema (nada se descarga). Tamaños fijos por rol.">
        <div className="space-y-2">
          <p className="page-title">Título de página · 24 px semibold</p>
          <p className="section-title">Título de sección · 16 px semibold</p>
          <p className="text-sm text-slate-900">Texto · 14 px. Datos de tablas y formularios.</p>
          <p className="text-sm text-slate-600">Texto secundario · 14 px slate-600</p>
          <p className="text-xs text-slate-600">Ayuda y metadatos · 12 px</p>
          <p className="font-mono text-xs text-slate-700">COT-20261208-00042 · Números de documento en monoespaciada</p>
        </div>
      </Section>

      <Section title="Botones" description="40 px de alto (32 px los pequeños), con icono junto al texto. Uno principal por zona.">
        <div className="flex flex-wrap items-center gap-3">
          <Button icon="plus" shortcut="new">Nuevo producto</Button>
          <Button variant="secondary" icon="pencil">Editar</Button>
          <Button variant="danger" icon="ban">Desactivar</Button>
          <Button variant="ghost" icon="eye">Ver</Button>
          <Button variant="link" icon="download">Descargar</Button>
          <Button iconEnd="arrow-right">Continuar</Button>
          <Button loading={loading} icon="save" onClick={() => { setLoading(true); setTimeout(() => setLoading(false), 1500); }}>
            {loading ? "Guardando…" : "Guardar"}
          </Button>
          <Button size="sm" variant="secondary" icon="chevron-left">Anterior</Button>
          <Button disabled icon="check">Deshabilitado</Button>
        </div>
      </Section>

      <Section title="Barra de filtros" description="Etiqueta visible encima, controles de 40 px, sugerencias al escribir y botones que nunca se salen de la tarjeta.">
        <form className="filter-bar mb-0" onSubmit={(event) => event.preventDefault()}>
          <label className="field-label">
            Nombre
            <SuggestInput source="gallery.names" value={name} onValueChange={setName} suggest={suggestNames} />
          </label>
          <label className="field-label">Desde<input type="date" className="field" /></label>
          <label className="field-label">Hasta<input type="date" className="field" /></label>
          <label className="field-label">Tamaño mín. (MB)<input type="number" className="field" /></label>
          <label className="field-label">Tamaño máx. (MB)<input type="number" className="field" /></label>
          <label className="field-label">Tipo<select className="field"><option>Todos</option></select></label>
          <label className="field-label">Integridad<select className="field"><option>Todas</option></select></label>
          <div className="filter-actions">
            <Button icon="search" type="submit">Buscar</Button>
            <Button icon="undo" variant="secondary">Limpiar</Button>
          </div>
        </form>
      </Section>

      <Section title="Formularios" description="El error reemplaza la ayuda y queda asociado al campo.">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Nombre completo *" hint="Como aparece en el documento." />
          <TextField label="Correo electrónico *" error="Ingrese un correo electrónico válido." defaultValue="ana@" />
          <label className="field-label">
            Motivo
            <textarea rows={3} className="field resize-y" placeholder="Explique el motivo" />
          </label>
          <div>
            <p className="field-label">Error en un bloque</p>
            <FieldError>Cada cantidad debe ser mayor que cero.</FieldError>
          </div>
        </div>
      </Section>

      <Section title="Estados y mensajes" description="El icono y el color repiten lo que dice el texto; nunca lo reemplazan.">
        <div className="flex flex-wrap gap-2">
          {TONES.map((tone) => (
            <Badge key={tone} tone={tone}>{tone}</Badge>
          ))}
        </div>
        <div className="flex flex-wrap gap-2" aria-label="Estados de una orden de trabajo">
          <Badge tone="warning">Pendiente</Badge>
          <Badge tone="info">Registrada en Odoo</Badge>
          <Badge tone="success">Conciliada</Badge>
          <Badge tone="neutral">Anulada</Badge>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Alert tone="info" role="none">La cotización preliminar es un rango estimado.</Alert>
          <Alert tone="success" role="none">Respaldo generado: IMSI-respaldo-20261208.enc.</Alert>
          <Alert tone="warning" role="none">Anúlela también en Odoo: ya fue exportada.</Alert>
          <Alert tone="danger" role="none" title="No fue posible guardar">Revise los campos marcados.</Alert>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <Loading>Cargando clientes…</Loading>
          <Button variant="secondary" icon="check-circle" onClick={() => showToast("Producto registrado.")}>
            Mostrar aviso
          </Button>
          <Button variant="secondary" icon="eye" onClick={() => setModal(true)}>Abrir diálogo</Button>
        </div>
      </Section>

      <Section title="Tabla" description="Encabezado en mayúsculas pequeñas, filas con realce al pasar el cursor.">
        <div className="table-wrap">
          <table className="w-full text-left text-sm">
            <thead className="table-head">
              <tr>
                <th scope="col" className="px-4 py-3">Número</th>
                <th scope="col" className="px-4 py-3">Cliente</th>
                <th scope="col" className="px-4 py-3">Estado</th>
                <th scope="col" className="px-4 py-3 text-right">Acción</th>
              </tr>
            </thead>
            <tbody>
              {[["OT-20261208-00001", "Colegio Ejemplo", "warning", "Pendiente"], ["OT-20261207-00002", "Institución Prueba", "success", "Conciliada"]].map(
                ([number, customer, tone, label]) => (
                  <tr key={number} className="table-row">
                    <td className="px-4 py-3 font-mono text-xs">{number}</td>
                    <td className="px-4 py-3 font-medium">{customer}</td>
                    <td className="px-4 py-3"><Badge tone={tone as Tone}>{label}</Badge></td>
                    <td className="px-4 py-3 text-right">
                      <span className="inline-flex items-center gap-1.5 text-sm font-medium text-accent-700"><Icon name="eye" /> Ver</span>
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Iconos" description="Siempre el mismo icono para la misma acción, en todas las pantallas.">
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {ICONS.map((icon) => (
            <li key={icon.name} className="flex items-center gap-3 rounded-(--radius-control) px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-50">
              <Icon name={icon.name} size={18} className="text-slate-700" />
              <span>{icon.action}</span>
              <span className="ml-auto font-mono text-xs text-slate-500">{icon.name}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Modal open={modal} title="Editar producto" description="Los cambios quedan en la auditoría." onClose={() => setModal(false)}>
        <div className="space-y-4">
          <TextField label="Descripción o nombre *" defaultValue="Silla escolar" />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setModal(false)}>Cancelar</Button>
            <Button icon="save" onClick={() => { setModal(false); showToast("Producto actualizado."); }}>Guardar cambios</Button>
          </div>
        </div>
      </Modal>
      <Toaster />
    </div>
  );
}
