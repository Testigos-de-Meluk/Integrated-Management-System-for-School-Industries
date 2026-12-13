import { useEffect } from "react";

/** The browser tab says where the user is (WCAG 2.4.2), e.g. "Iniciar sesión · IMSI". */
export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = title;
  }, [title]);
}
