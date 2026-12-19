import type { Fonte } from "./tipos";

/** Eventos de POST /rag/ask/stream */
export type EventoResposta =
  | { evento: "conversation" | "done" | "stopped"; dados: { conversation_id: number } }
  | { evento: "sources"; dados: Fonte[] }
  | { evento: "token"; dados: { text: string } }
  | { evento: "error"; dados: { detail: string } };

export async function* lerEventos(corpo: ReadableStream<Uint8Array>): AsyncGenerator<EventoResposta> {
  const leitor = corpo.pipeThrough(new TextDecoderStream() as ReadableWritablePair<string, Uint8Array>).getReader();
  let resto = "";
  for (;;) {
    const { value, done } = await leitor.read();
    if (done) return;
    resto += value;
    const blocos = resto.split("\n\n");
    resto = blocos.pop()!;
    for (const bloco of blocos) {
      const evento = bloco.match(/^event: (.+)$/m)?.[1];
      const dados = bloco.match(/^data: (.+)$/m)?.[1];
      if (evento && dados) yield { evento, dados: JSON.parse(dados) } as EventoResposta;
    }
  }
}
