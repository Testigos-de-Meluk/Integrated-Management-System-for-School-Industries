import { useState } from "react";

import { CustomerFormModal } from "@/features/customers/CustomerFormModal";
import { CustomerPicker } from "@/features/customers/CustomerPicker";
import { Button } from "@/shared/ui/Button";

export type ChosenCustomer = { id: string; tax_id: string; name: string };

/**
 * Finds a registered customer while typing (NIT, document or name) or registers a new one.
 * Only active customers can be chosen for a work order.
 */
export function CustomerLookup({
  chosen,
  onChoose,
}: {
  chosen: ChosenCustomer | null;
  onChoose: (customer: ChosenCustomer | null) => void;
}) {
  const [registering, setRegistering] = useState(false);

  if (chosen) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-slate-50 p-3 text-sm">
        <div>
          <p className="font-medium">{chosen.name}</p>
          <p className="text-xs text-slate-500">{chosen.tax_id}</p>
        </div>
        <Button variant="link" onClick={() => onChoose(null)}>
          Cambiar cliente
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-2 text-sm">
      <CustomerPicker onPick={(c) => onChoose({ id: c.id, tax_id: c.tax_id, name: c.name })} />
      <p className="text-xs text-slate-500">
        ¿No está registrado?{" "}
        <button type="button" className="text-accent-700 hover:underline" onClick={() => setRegistering(true)}>
          Registrar cliente
        </button>{" "}
        y luego búsquelo aquí.
      </p>
      <CustomerFormModal open={registering} customer={null} onClose={() => setRegistering(false)} />
    </div>
  );
}
