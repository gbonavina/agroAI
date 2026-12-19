import { cn } from "@/lib/utils";

/** Símbolo: um talhão cortado pelos carreadores. */
export function Marca({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-heading text-2xl font-bold tracking-tight", className)}>
      <svg viewBox="4 6 23 21" className="h-6 w-auto" aria-hidden="true">
        <path d="M9 8 25 11 22 25 6 21Z" fill="var(--ipe)" />
        <path d="m7.5 14.5 16.3 3.3M17 9.5l-3 13.5" stroke="var(--mata)" strokeWidth="2" fill="none" />
      </svg>
      AgroIA
    </span>
  );
}
