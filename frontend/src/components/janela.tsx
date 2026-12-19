"use client";

import { AlertDialog } from "@base-ui/react/alert-dialog";
import { Dialog } from "@base-ui/react/dialog";
import { X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { mensagemDe } from "@/lib/api";
import { Aviso } from "./campo";
import { Button } from "./ui/button";

const FUNDO = "fixed inset-0 z-[1000] bg-sebe-funda/70 transition-opacity duration-200 data-[ending-style]:opacity-0 data-[starting-style]:opacity-0";
const CAIXA =
  "fixed top-1/2 left-1/2 z-[1001] max-h-[90svh] w-[min(30rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-lg bg-card p-6 shadow-2xl transition-[opacity,scale] duration-200 data-[ending-style]:scale-95 data-[ending-style]:opacity-0 data-[starting-style]:scale-95 data-[starting-style]:opacity-0";

/** Janela de formulário. Fica aberta enquanto `aberta`; o conteúdo é remontado a cada abertura. */
export function Janela({
  titulo,
  aberta,
  aoFechar,
  children,
}: {
  titulo: string;
  aberta: boolean;
  aoFechar: () => void;
  children: ReactNode;
}) {
  return (
    <Dialog.Root open={aberta} onOpenChange={(a) => !a && aoFechar()}>
      <Dialog.Portal>
        <Dialog.Backdrop className={FUNDO} />
        <Dialog.Popup className={CAIXA}>
          <div className="mb-5 flex items-start justify-between gap-4">
            <Dialog.Title className="text-2xl font-bold">{titulo}</Dialog.Title>
            <Dialog.Close render={<Button variant="ghost" size="icon-sm" aria-label="Fechar" />}>
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Pergunta antes de excluir. */
export function ConfirmarExclusao({
  titulo,
  consequencia,
  acao,
  aberta,
  aoFechar,
  aoConfirmar,
}: {
  titulo: string;
  consequencia: string;
  acao: string;
  aberta: boolean;
  aoFechar: () => void;
  aoConfirmar: () => Promise<void>;
}) {
  const [excluindo, setExcluindo] = useState(false);
  const [erro, setErro] = useState("");

  async function confirmar() {
    setExcluindo(true);
    setErro("");
    try {
      await aoConfirmar();
      aoFechar();
    } catch (e) {
      setErro(mensagemDe(e));
    } finally {
      setExcluindo(false);
    }
  }

  return (
    <AlertDialog.Root open={aberta} onOpenChange={(a) => !a && aoFechar()}>
      <AlertDialog.Portal>
        <AlertDialog.Backdrop className={FUNDO} />
        <AlertDialog.Popup className={CAIXA}>
          <AlertDialog.Title className="text-2xl font-bold">{titulo}</AlertDialog.Title>
          <AlertDialog.Description className="mt-2 mb-5 text-muted-foreground">{consequencia}</AlertDialog.Description>
          <Aviso>{erro}</Aviso>
          <div className="mt-5 flex justify-end gap-2">
            <AlertDialog.Close render={<Button variant="outline" />}>Cancelar</AlertDialog.Close>
            <Button
              className="bg-destructive text-white hover:bg-destructive/85"
              disabled={excluindo}
              onClick={confirmar}
            >
              {acao}
            </Button>
          </div>
        </AlertDialog.Popup>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
