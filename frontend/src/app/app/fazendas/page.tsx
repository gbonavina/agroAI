import type { Metadata } from "next";
import { Fazendas } from "@/components/app/fazendas";

export const metadata: Metadata = { title: "Fazendas" };

export default function PaginaFazendas() {
  return <Fazendas />;
}
