"use client";

import { useState, type SubmitEvent } from "react";
import { Aviso, Campo } from "@/components/campo";
import { Selecao } from "@/components/selecao";
import { Button } from "@/components/ui/button";
import { enviar, mensagemDe } from "@/lib/api";
import { hojeIso } from "@/lib/datas";
import { CULTURAS, LISTA_CULTURAS, type Safra } from "@/lib/tipos";

const OPCOES = LISTA_CULTURAS.map((c) => ({ value: c, label: CULTURAS[c], cor: `var(--${c})` }));

/** `caminho` é a coleção de safras do talhão. */
export function FormSafra({ caminho, safra, aoSalvar }: { caminho: string; safra?: Safra; aoSalvar: () => void }) {
  const [plantio, setPlantio] = useState(safra?.planting_date ?? "");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  async function salvar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const dados = Object.fromEntries(new FormData(e.currentTarget));
    const corpo = { ...dados, harvest_date: dados.harvest_date || null };
    setErro("");
    setSalvando(true);
    try {
      if (safra) await enviar("PATCH", `${caminho}/${safra.id}`, corpo);
      else await enviar("POST", caminho, corpo);
      aoSalvar();
    } catch (e) {
      setErro(mensagemDe(e));
      setSalvando(false);
    }
  }

  return (
    <form onSubmit={salvar} className="space-y-4">
      <Selecao rotulo="Cultura" name="crop" opcoes={OPCOES} vazio="Escolha" defaultValue={safra?.crop} required />
      <Campo rotulo="Plantio" name="planting_date" type="date" value={plantio} onChange={(e) => setPlantio(e.target.value)} required />
      <Campo
        rotulo="Previsão de colheita"
        name="expected_harvest_date"
        type="date"
        min={plantio}
        defaultValue={safra?.expected_harvest_date}
        required
      />
      <Campo
        rotulo="Colheita"
        name="harvest_date"
        type="date"
        min={plantio}
        max={hojeIso()}
        defaultValue={safra?.harvest_date ?? ""}
        dica="Preencha quando já tiver colhido."
      />
      <Aviso>{erro}</Aviso>
      <Button type="submit" className="w-full" disabled={salvando}>
        {safra ? "Salvar" : "Registrar safra"}
      </Button>
    </form>
  );
}
