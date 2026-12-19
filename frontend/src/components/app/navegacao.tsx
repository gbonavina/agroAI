"use client";

import { House, LogOut, Map, MessageCircleQuestion } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import useSWR from "swr";
import { Marca } from "@/components/marca";
import { buscar } from "@/lib/api";
import type { Usuario } from "@/lib/tipos";
import { cn } from "@/lib/utils";

const ITENS = [
  { href: "/app", nome: "Início", Icone: House },
  { href: "/app/perguntas", nome: "Perguntas", Icone: MessageCircleQuestion },
  { href: "/app/fazendas", nome: "Fazendas", Icone: Map },
];

function Itens({ atual }: { atual?: string }) {
  return ITENS.map(({ href, nome, Icone }) => {
    const ativo = href === "/app" ? atual === href : atual?.startsWith(href);
    return (
      <Link
        key={href}
        href={href}
        aria-current={ativo ? "page" : undefined}
        className={cn(
          "inline-flex h-12 items-center rounded-full px-2.5 font-semibold max-sm:flex-col max-sm:justify-center max-sm:text-xs sm:h-11 sm:gap-2 sm:px-4",
          ativo ? "bg-broto text-sebe-funda" : "hover:bg-white/15",
        )}
      >
        <Icone className="size-5" aria-hidden="true" />
        {nome}
      </Link>
    );
  });
}

function ItensComRota() {
  return <Itens atual={usePathname()} />;
}

async function sair() {
  await fetch("/api/auth/sair", { method: "POST" });
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- carga completa, para apagar da memória os dados da conta
  window.location.assign("/");
}

export function Navegacao() {
  const { data: usuario } = useSWR("/users/me", buscar<Usuario>);
  return (
    <header className="flex h-16 shrink-0 items-center gap-2 sebe bg-sebe px-3 text-creme sm:gap-6 sm:px-5">
      <Marca className="hidden sm:inline-flex [&_path:last-child]:stroke-mata" />
      <nav className="flex gap-1" aria-label="Principal">
        <Suspense fallback={<Itens />}>
          <ItensComRota />
        </Suspense>
      </nav>
      <span className="ml-auto hidden truncate text-white/85 md:block">{usuario?.email}</span>
      <button
        type="button"
        onClick={sair}
        className="ml-auto inline-flex h-11 cursor-pointer items-center gap-2 rounded-lg px-3 font-semibold hover:bg-white/15 md:ml-0"
      >
        <LogOut className="size-5" aria-hidden="true" />
        <span className="max-sm:sr-only">Sair</span>
      </button>
    </header>
  );
}
