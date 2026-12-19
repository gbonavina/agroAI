"use client";

import { MessageCircleQuestion, Plus } from "lucide-react";
import Link from "next/link";
import useSWR from "swr";
import { Aviso } from "@/components/campo";
import { Button, buttonVariants } from "@/components/ui/button";
import { buscarTudo, mensagemDe } from "@/lib/api";
import type { Fazenda } from "@/lib/tipos";
import { cn } from "@/lib/utils";
import { Previsao } from "./previsao";

/** Cada fazenda pede a própria previsão: além disso, a lista completa fica em Fazendas. */
const NO_PAINEL = 6;

export function Inicio() {
  const { data: fazendas, error, isValidating, mutate } = useSWR("/farms", buscarTudo<Fazenda>);

  return (
    <main className="h-full overflow-y-auto">
      <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-10">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-4xl font-bold tracking-tight">Início</h1>
          <Link href="/app/perguntas" className={buttonVariants({ variant: "default" })}>
            <MessageCircleQuestion aria-hidden="true" /> Fazer uma pergunta
          </Link>
        </div>

        <div className="mt-8">
          {error && !fazendas && (
            <div className="space-y-3">
              <Aviso>{mensagemDe(error)}</Aviso>
              <Button variant="outline" disabled={isValidating} onClick={() => mutate()}>Tentar de novo</Button>
            </div>
          )}

          {!fazendas && !error && (
            <div role="status" className="grid gap-5 lg:grid-cols-2">
              <span className="sr-only">Buscando suas fazendas…</span>
              {[0, 1].map((i) => (
                <div key={i} className={cn("h-64 animate-pulse rounded-lg bg-muted", i > 0 && "max-lg:hidden")} />
              ))}
            </div>
          )}

          {fazendas?.length === 0 && (
            <div className="max-w-[50ch] space-y-5">
              <p className="text-lg leading-relaxed">
                Cadastre a sua fazenda para ver aqui a previsão do tempo dos próximos 7 dias.
              </p>
              <Link href="/app/fazendas" className={buttonVariants({ variant: "default" })}>
                <Plus aria-hidden="true" /> Cadastrar fazenda
              </Link>
            </div>
          )}

          {!!fazendas?.length && (
            <ul className="grid gap-5 lg:grid-cols-2">
              {fazendas.slice(0, NO_PAINEL).map((f) => (
                <li key={f.id} className="min-w-0 rounded-lg border bg-card p-4 sm:p-6">
                  <h2 className="text-2xl font-semibold">
                    <Link href={`/app/fazendas/${f.id}`} className="wrap-break-word hover:underline">{f.name}</Link>
                  </h2>
                  <p className="mb-4 text-muted-foreground">{f.municipality}, {f.state}</p>
                  <Previsao fazendaId={f.id} />
                </li>
              ))}
            </ul>
          )}
          {fazendas && fazendas.length > NO_PAINEL && (
            <Link href="/app/fazendas" className="mt-8 inline-block font-semibold text-link underline underline-offset-4">
              Ver todas as {fazendas.length} fazendas
            </Link>
          )}
        </div>
      </div>
    </main>
  );
}
