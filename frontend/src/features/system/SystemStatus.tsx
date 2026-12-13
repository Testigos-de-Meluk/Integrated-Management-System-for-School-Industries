import { useHealth } from "./useHealth";

const LABELS: Record<string, string> = {
  database: "Base de datos",
  redis: "Cola de tareas (Redis)",
};

export function SystemStatus() {
  const { data, isPending, isError } = useHealth();

  if (isPending) {
    return <p className="text-slate-500">Consultando el estado del sistema…</p>;
  }
  if (isError) {
    return <p className="text-danger-700">No fue posible conectar con el servidor.</p>;
  }

  const ok = data.status === "ok";
  // The server first, with a status dot; its parts below, smaller (they explain the first line).
  return (
    <div>
      <p className={`flex items-center gap-2 font-medium ${ok ? "text-success-800" : "text-danger-700"}`}>
        <span aria-hidden="true" className={`h-2 w-2 rounded-full ${ok ? "bg-success-600" : "bg-danger-600"}`} />
        Servidor: {ok ? "operativo" : "con fallas"}
      </p>
      <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 pl-4 text-xs text-slate-600">
        {Object.entries(data.checks).map(([name, state]) => (
          <li key={name} className={state === "ok" ? "" : "font-medium text-danger-700"}>
            {LABELS[name] ?? name}: {state === "ok" ? "disponible" : "no disponible"}
          </li>
        ))}
      </ul>
    </div>
  );
}
