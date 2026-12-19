import type { Metadata } from "next";
import Link from "next/link";
import { FormConta } from "@/components/form-conta";

export const metadata: Metadata = { title: "Criar conta" };

export default function CriarConta() {
  return (
    <>
      <h1 className="text-4xl font-bold tracking-tight">Criar conta</h1>
      <FormConta acao="criar-conta" />
      <p className="mt-6">
        Já tem conta?{" "}
        <Link href="/entrar" className="font-semibold text-link underline underline-offset-4">Entrar</Link>
      </p>
    </>
  );
}
