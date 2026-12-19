"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";
import { Aviso } from "@/components/campo";
import { Janela } from "@/components/janela";
import { Button } from "@/components/ui/button";
import { buscarTudo, mensagemDe } from "@/lib/api";
import type { Fazenda } from "@/lib/tipos";
import { FormFazenda } from "./form-fazenda";

export function Fazendas() {
  const router = useRouter();
  const { data: fazendas, error, mutate } = useSWR("/farms", buscarTudo<Fazenda>);
  const [criando, setCriando] = useState(false);

  return (
    <main className="h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-5 py-10 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-4xl font-bold tracking-tight">Fazendas</h1>
          <Button onClick={() => setCriando(true)}>
            <Plus aria-hidden="true" /> Cadastrar fazenda
          </Button>
        </div>

        <div className="mt-8">
          {error && <Aviso>{mensagemDe(error)}</Aviso>}
          {!fazendas && !error && <p className="text-muted-foreground">Buscando suas fazendas…</p>}
          {fazendas?.length === 0 && (
            <p className="max-w-[50ch] text-lg leading-relaxed">
              Cadastre a primeira fazenda com nome e município. Em seguida o mapa abre na região, pronto para você
              desenhar os talhões.
            </p>
          )}
          {!!fazendas?.length && (
            <ul className="divide-y border-y">
              {fazendas.map((f, i) => (
                <li
                  key={f.id}
                  className="animate-in fade-in slide-in-from-bottom-3 fill-mode-both duration-500"
                  style={{ animationDelay: `${Math.min(i, 10) * 60}ms` }}
                >
                  <Link href={`/app/fazendas/${f.id}`} className="block px-2 py-5 transition-all hover:bg-brisa hover:pl-5">
                    <span className="block font-heading text-2xl font-semibold">{f.name}</span>
                    <span className="text-muted-foreground">{f.municipality}, {f.state}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <Janela titulo="Cadastrar fazenda" aberta={criando} aoFechar={() => setCriando(false)}>
        <FormFazenda
          aoSalvar={(f) => {
            mutate();
            setCriando(false);
            router.push(`/app/fazendas/${f.id}`);
          }}
        />
      </Janela>
    </main>
  );
}
