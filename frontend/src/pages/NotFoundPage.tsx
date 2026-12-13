import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="page-title">Página no encontrada</h1>
      <Link to="/" className="mt-4 inline-flex items-center gap-2 font-medium text-accent-700 underline">
        Volver al inicio
      </Link>
    </div>
  );
}
