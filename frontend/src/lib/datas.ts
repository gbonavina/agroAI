const DIA = 86_400_000;

/** "2026-03-01" como data em UTC, para não mudar de dia com o fuso. */
export const lerData = (iso: string) => new Date(`${iso}T00:00:00Z`);

/** Data de hoje do usuário, em "AAAA-MM-DD". */
export function hojeIso() {
  const d = new Date();
  const dois = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dois(d.getMonth() + 1)}-${dois(d.getDate())}`;
}

export const diasEntre = (a: string, b: string) =>
  Math.round((lerData(b).getTime() - lerData(a).getTime()) / DIA);

export const formatarData = (iso: string) =>
  lerData(iso).toLocaleDateString("pt-BR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
