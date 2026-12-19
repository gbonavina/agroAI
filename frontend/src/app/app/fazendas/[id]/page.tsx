import type { Metadata } from "next";
import { Suspense } from "react";
import { PainelFazenda } from "@/components/app/painel-fazenda";

export const metadata: Metadata = { title: "Fazenda" };

export default function PaginaFazenda() {
  return (
    <Suspense fallback={<p className="p-8 text-muted-foreground">Abrindo a fazenda…</p>}>
      <PainelFazenda />
    </Suspense>
  );
}
