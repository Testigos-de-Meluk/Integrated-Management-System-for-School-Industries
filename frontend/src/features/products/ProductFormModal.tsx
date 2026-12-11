import { zodResolver } from "@hookform/resolvers/zod";
import { useId, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { listSuggestions } from "@/shared/api/suggestions";
import { applyServerErrors } from "@/shared/forms/serverErrors";
import { Button } from "@/shared/ui/Button";
import { Modal } from "@/shared/ui/Modal";
import { TextField } from "@/shared/ui/TextField";

import { useCreateProduct, useUpdateProduct, type Product } from "./api";
import { Alert, FieldError } from "@/shared/ui/Feedback";
import { SuggestInput } from "@/shared/ui/SuggestInput";
import { showToast } from "@/shared/ui/toast";

const REQUIRED = "Este campo es obligatorio.";

// Same rules as the backend domain; the server remains the final authority.
const schema = z.object({
  code: z
    .string()
    .trim()
    .min(1, REQUIRED)
    .max(30, "Máximo 30 caracteres.")
    .regex(/^[A-Za-z0-9][A-Za-z0-9-]*$/, "Use solo letras, números y guiones (por ejemplo, SIL-001)."),
  name: z.string().trim().min(1, REQUIRED).max(200, "Máximo 200 caracteres."),
  unit_of_measure: z.string().trim().min(1, REQUIRED).max(30, "Máximo 30 caracteres."),
});

type FormValues = z.infer<typeof schema>;

/** The units already used in the catalog (the field still accepts a new one). */
const suggestUnits = listSuggestions<Product>("/products/", "unit_of_measure", (r) => r.unit_of_measure);

/** Registers a new product, or edits name and unit of an existing one (the code is read-only). */
export function ProductFormModal({
  open,
  product,
  onClose,
  onSaved,
}: {
  open: boolean;
  product: Product | null;
  onClose: () => void;
  /** Called with the saved product; the page decides how to show it. */
  onSaved?: (product: Product, created: boolean) => void;
}) {
  // The form is created when the dialog opens, already with its values. Resetting it afterwards
  // in an effect erased what the user had typed in the first milliseconds.
  return (
    <Modal open={open} title={product ? "Editar producto" : "Nuevo producto"} onClose={onClose}>
      <ProductForm product={product} onClose={onClose} onSaved={onSaved} />
    </Modal>
  );
}

function ProductForm({
  product,
  onClose,
  onSaved,
}: {
  product: Product | null;
  onClose: () => void;
  onSaved?: (product: Product, created: boolean) => void;
}) {
  const isEdit = product !== null;
  const unitId = useId();
  const createProduct = useCreateProduct();
  const updateProduct = useUpdateProduct();
  const [generalError, setGeneralError] = useState<string | null>(null);

  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      code: product?.code ?? "",
      name: product?.name ?? "",
      unit_of_measure: product?.unit_of_measure ?? "Unidad",
    },
  });

  const onSubmit = async (values: FormValues) => {
    setGeneralError(null);
    try {
      const saved = product
        ? await updateProduct.mutateAsync({
            id: product.id,
            name: values.name,
            unit_of_measure: values.unit_of_measure,
          })
        : await createProduct.mutateAsync(values);
      if (onSaved) onSaved(saved, !product);
      else showToast(product ? "Producto actualizado." : "Producto registrado.");
      onClose();
    } catch (error) {
      setGeneralError(applyServerErrors(error, values, setError));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      <TextField
        label="Código *"
        disabled={isEdit}
        hint={isEdit ? "El código no se puede modificar." : "Ejemplo: SIL-001"}
        error={errors.code?.message}
        {...register("code")}
      />
      <TextField label="Descripción o nombre *" error={errors.name?.message} {...register("name")} />
      <div>
        <label htmlFor={unitId} className="mb-1.5 block text-sm font-medium text-slate-700">
          Unidad de medida *
        </label>
        <Controller
          control={control}
          name="unit_of_measure"
          render={({ field }) => (
            <SuggestInput
              id={unitId}
              name={field.name}
              source="products.unit"
              minLength={0}
              value={field.value}
              onValueChange={field.onChange}
              onBlur={field.onBlur}
              suggest={suggestUnits}
              aria-invalid={Boolean(errors.unit_of_measure)}
              aria-describedby={errors.unit_of_measure ? `${unitId}-error` : `${unitId}-hint`}
            />
          )}
        />
        {errors.unit_of_measure ? (
          <FieldError id={`${unitId}-error`}>{errors.unit_of_measure.message}</FieldError>
        ) : (
          <p id={`${unitId}-hint`} className="mt-1 text-xs text-slate-600">
            Elija una de las que ya usa el catálogo o escriba una nueva (por ejemplo, Juego o Kg).
          </p>
        )}
      </div>

      {generalError && (
        <Alert tone="danger">
          {generalError}
        </Alert>
      )}

      <div className="flex justify-end gap-2 pt-2">
        <Button variant="secondary" onClick={onClose}>
          Cancelar
        </Button>
        <Button icon="save" type="submit" loading={isSubmitting}>
          {isSubmitting ? "Guardando…" : isEdit ? "Guardar cambios" : "Registrar producto"}
        </Button>
      </div>
    </form>
  );
}
