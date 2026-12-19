"use client";

import { useState, type SubmitEvent } from "react";
import { Aviso, Campo } from "./campo";
import { Button } from "./ui/button";

export function FormConta({ acao }: { acao: "entrar" | "criar-conta" }) {
  const nova = acao === "criar-conta";
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const dados = Object.fromEntries(new FormData(e.currentTarget));
    setErro("");
    setEnviando(true);
    try {
      const r = await fetch(`/api/auth/${acao}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(dados),
      });
      if (r.ok) {
        // carga completa: descarta qualquer dado em memória de outra conta
        window.location.assign(nova ? "/app/fazendas" : "/app/perguntas");
        return;
      }
      setErro((await r.json()).detail);
    } catch {
      setErro("Sem conexão. Verifique a internet e tente de novo.");
    }
    setEnviando(false);
  }

  return (
    <form onSubmit={enviar} className="mt-8 space-y-5">
      <Campo rotulo="E-mail" name="email" type="email" autoComplete="email" required />
      <Campo
        rotulo="Senha"
        name="password"
        type="password"
        autoComplete={nova ? "new-password" : "current-password"}
        required
        minLength={nova ? 8 : undefined}
        maxLength={128}
        dica={nova ? "No mínimo 8 caracteres." : undefined}
      />
      <Aviso>{erro}</Aviso>
      <Button type="submit" size="lg" className="w-full" disabled={enviando}>
        {nova ? "Criar conta" : "Entrar"}
      </Button>
    </form>
  );
}
