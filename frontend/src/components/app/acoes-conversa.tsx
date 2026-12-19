"use client";

import { Menu } from "@base-ui/react/menu";
import { Ellipsis, Pencil, Trash2 } from "lucide-react";
import { useState, type SubmitEvent } from "react";
import { Aviso, Campo } from "@/components/campo";
import { ConfirmarExclusao, Janela } from "@/components/janela";
import { Button } from "@/components/ui/button";
import { enviar, mensagemDe } from "@/lib/api";
import type { Conversa } from "@/lib/tipos";

const ITEM =
  "flex h-11 cursor-pointer items-center gap-2.5 rounded-md px-3 font-semibold outline-none data-[highlighted]:bg-brisa [&_svg]:size-4";

/** Menu de uma conversa do histórico, com renomear e excluir. */
export function AcoesConversa({
  conversa,
  aoRenomear,
  aoExcluir,
}: {
  conversa: Conversa;
  aoRenomear: () => void;
  aoExcluir: () => void;
}) {
  const [aberta, setAberta] = useState<"renomear" | "excluir" | null>(null);
  const fechar = () => setAberta(null);

  return (
    <>
      <Menu.Root>
        <Menu.Trigger
          render={<Button variant="ghost" size="icon-sm" aria-label={`Opções da conversa ${conversa.title}`} />}
        >
          <Ellipsis />
        </Menu.Trigger>
        <Menu.Portal>
          <Menu.Positioner align="end" sideOffset={4} className="z-50">
            <Menu.Popup className="min-w-40 rounded-lg border bg-white p-1 shadow-lg outline-none">
              <Menu.Item className={ITEM} onClick={() => setAberta("renomear")}>
                <Pencil aria-hidden="true" /> Renomear
              </Menu.Item>
              <Menu.Item className={`${ITEM} text-destructive`} onClick={() => setAberta("excluir")}>
                <Trash2 aria-hidden="true" /> Excluir
              </Menu.Item>
            </Menu.Popup>
          </Menu.Positioner>
        </Menu.Portal>
      </Menu.Root>

      <Janela titulo="Renomear conversa" aberta={aberta === "renomear"} aoFechar={fechar}>
        <FormNome
          conversa={conversa}
          aoSalvar={() => {
            aoRenomear();
            fechar();
          }}
        />
      </Janela>
      <ConfirmarExclusao
        titulo="Excluir esta conversa?"
        consequencia={`“${conversa.title}” e as respostas dela serão apagadas. Não dá para desfazer.`}
        acao="Excluir conversa"
        aberta={aberta === "excluir"}
        aoFechar={fechar}
        aoConfirmar={async () => {
          await enviar("DELETE", `/conversations/${conversa.id}`);
          aoExcluir();
        }}
      />
    </>
  );
}

function FormNome({ conversa, aoSalvar }: { conversa: Conversa; aoSalvar: () => void }) {
  const [nome, setNome] = useState(conversa.title);
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  async function salvar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setErro("");
    setSalvando(true);
    try {
      await enviar("PATCH", `/conversations/${conversa.id}`, { title: nome });
      aoSalvar();
    } catch (e) {
      setErro(mensagemDe(e));
      setSalvando(false);
    }
  }

  return (
    <form onSubmit={salvar} className="space-y-4">
      <Campo rotulo="Nome" value={nome} onChange={(e) => setNome(e.target.value)} required maxLength={120} />
      <Aviso>{erro}</Aviso>
      <Button type="submit" className="w-full" disabled={salvando || !nome.trim()}>Salvar</Button>
    </form>
  );
}
