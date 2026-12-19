import { useSyncExternalStore } from "react";

const CONSULTA = "(prefers-reduced-motion: reduce)";

function assinar(avisar: () => void) {
  const m = window.matchMedia(CONSULTA);
  m.addEventListener("change", avisar);
  return () => m.removeEventListener("change", avisar);
}

/**
 * Se a pessoa pediu menos movimento no sistema. O useReducedMotion do motion já difere do
 * HTML do servidor na primeira renderização; este só muda depois da hidratação.
 */
export const useMenosMovimento = () =>
  useSyncExternalStore(assinar, () => window.matchMedia(CONSULTA).matches, () => false);
