import type { Metadata } from "next";
import { Suspense } from "react";
import { Perguntas } from "@/components/app/perguntas";

export const metadata: Metadata = { title: "Perguntas" };

export default function PaginaPerguntas() {
  return (
    <Suspense fallback={<p className="p-8 text-muted-foreground">Abrindo suas perguntas…</p>}>
      <Perguntas />
    </Suspense>
  );
}
