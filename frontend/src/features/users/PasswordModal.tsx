import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { applyServerErrors } from "@/shared/forms/serverErrors";
import { Button } from "@/shared/ui/Button";
import { Modal } from "@/shared/ui/Modal";
import { TextField } from "@/shared/ui/TextField";

import { useChangePassword, type UserAccount } from "./api";
import { PASSWORD_RULE, refinePassword } from "./passwordRules";
import { Alert } from "@/shared/ui/Feedback";
import { showToast } from "@/shared/ui/toast";

const schema = z
  .object({ password: z.string().optional(), generate_password: z.boolean() })
  .superRefine(refinePassword);
type Values = z.infer<typeof schema>;

/** US 1.19: new password (manual or generated), emailed to the user. */
export function PasswordModal({ user, onClose }: { user: UserAccount | null; onClose: () => void }) {
  // Created when the dialog opens, already with its values (see ProductFormModal).
  return (
    <Modal open={user !== null} title="Cambiar contraseña" onClose={onClose}>
      {user && <PasswordForm user={user} onClose={onClose} />}
    </Modal>
  );
}

function PasswordForm({ user, onClose }: { user: UserAccount; onClose: () => void }) {
  const changePassword = useChangePassword();
  const [generalError, setGeneralError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { password: "", generate_password: true },
  });
  const generate = watch("generate_password");

  const onSubmit = async (values: Values) => {
    try {
      await changePassword.mutateAsync({
        id: user.id,
        generate_password: values.generate_password,
        password: values.generate_password ? undefined : values.password,
      });
      showToast("Contraseña cambiada.");
      onClose();
    } catch (error) {
      setGeneralError(applyServerErrors(error, values, setError));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-3 text-sm">
      <p>
        Cuenta: <span className="font-medium">{user.full_name}</span> ({user.email})
      </p>
      <label className="flex items-center gap-2">
        <input type="radio" checked={generate} onChange={() => setValue("generate_password", true)} />
        Generar una contraseña nueva (recomendado)
      </label>
      <label className="flex items-center gap-2">
        <input type="radio" checked={!generate} onChange={() => setValue("generate_password", false)} />
        Ingresarla manualmente
      </label>
      {!generate && (
        <TextField
          label="Nueva contraseña"
          type="password"
          autoComplete="new-password"
          hint={PASSWORD_RULE}
          error={errors.password?.message}
          {...register("password")}
        />
      )}
      <Alert tone="warning" role="none">
        La nueva contraseña se enviará por correo y se cerrarán las sesiones abiertas de esta
        cuenta.
      </Alert>
      {generalError && (
        <Alert tone="danger">
          {generalError}
        </Alert>
      )}
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>
          Cancelar
        </Button>
        <Button icon="key" type="submit" loading={isSubmitting}>
          {isSubmitting ? "Guardando…" : "Cambiar contraseña"}
        </Button>
      </div>
    </form>
  );
}
