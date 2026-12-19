import type { Metadata } from "next";
import Link from "next/link";
import { FormConta } from "@/components/form-conta";

export const metadata: Metadata = { title: "Entrar" };

export default function Entrar() {
  return (
    <>
      <h1 className="text-4xl font-bold tracking-tight">Entrar</h1>
      <FormConta acao="entrar" />
      <p className="mt-6">
        Ainda não tem conta?{" "}
        <Link href="/criar-conta" className="font-semibold text-mata underline underline-offset-4">Criar conta</Link>
      </p>
    </>
  );
}
