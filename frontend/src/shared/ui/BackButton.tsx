import { useLocation, useNavigate } from "react-router";

import { buttonClass } from "./buttonStyles";
import { Icon } from "./Icon";

/**
 * "← Volver" at the top of a detail page. It goes back to where the user came from (the list with
 * its filters, the home page, a customer's history); opened from a link or a new tab, to `to`.
 */
export function BackButton({ to, label }: { to: string; label: string }) {
  const navigate = useNavigate();
  const location = useLocation();
  // React Router names the first page of the tab "default": there is nothing to go back to.
  const hasHistory = location.key !== "default";
  return (
    <button
      type="button"
      onClick={() => (hasHistory ? navigate(-1) : navigate(to))}
      className={`${buttonClass("ghost", "sm")} -ml-2`}
    >
      <Icon name="arrow-left" size={16} />
      {label}
    </button>
  );
}
