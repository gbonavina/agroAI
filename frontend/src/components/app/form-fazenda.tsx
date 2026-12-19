"use client";

import { useState, type SubmitEvent } from "react";
import { Aviso, Campo } from "@/components/campo";
import { Selecao } from "@/components/selecao";
import { Button } from "@/components/ui/button";
import { enviar, mensagemDe } from "@/lib/api";
import { useMunicipios } from "@/lib/ibge";
import { UFS, type Fazenda } from "@/lib/tipos";

const OPCOES = UFS.map((u) => ({ value: u as string, label: u }));

export function FormFazenda({ fazenda, aoSalvar }: { fazenda?: Fazenda; aoSalvar: (f: Fazenda) => void }) {
  const [uf, setUf] = useState(fazenda?.state ?? "");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const municipios = useMunicipios(uf);

  async function salvar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const dados = Object.fromEntries(new FormData(e.currentTarget));
    setErro("");
    setSalvando(true);
    try {
      aoSalvar(
        fazenda
          ? await enviar<Fazenda>("PATCH", `/farms/${fazenda.id}`, dados)
          : await enviar<Fazenda>("POST", "/farms", dados),
      );
    } catch (e) {
      setErro(mensagemDe(e));
      setSalvando(false);
    }
  }

  return (
    <form onSubmit={salvar} className="space-y-4">
      <Campo rotulo="Nome da fazenda" name="name" defaultValue={fazenda?.name} required maxLength={120} />
      <div className="grid grid-cols-[6rem_1fr] gap-3">
        <Selecao rotulo="Estado" name="state" opcoes={OPCOES} vazio="UF" defaultValue={uf || undefined} aoMudar={setUf} required />
        <Campo
          rotulo="Município"
          name="municipality"
          list="municipios"
          autoComplete="off"
          defaultValue={fazenda?.municipality}
          required
          maxLength={120}
        />
        <datalist id="municipios">
          {municipios.map((m) => <option key={m} value={m} />)}
        </datalist>
      </div>
      <Aviso>{erro}</Aviso>
      <Button type="submit" className="w-full" disabled={salvando}>
        {fazenda ? "Salvar" : "Cadastrar fazenda"}
      </Button>
    </form>
  );
}
