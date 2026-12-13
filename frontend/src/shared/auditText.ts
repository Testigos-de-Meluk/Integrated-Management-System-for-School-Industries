/** Words without accents or case, to compare labels ("Sesión" is inside "Cierre de sesión"). */
function plain(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * "Cierre de sesión" instead of "Cierre de sesión · Sesión": the entity is left out when the action
 * already names it, so activity lines read like a sentence and never repeat a word.
 */
export function entityAfterAction(actionLabel: string, entityLabel: string): string | null {
  return plain(actionLabel).includes(plain(entityLabel)) ? null : entityLabel;
}
