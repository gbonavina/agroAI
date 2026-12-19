import type { Metadata } from "next";
import { Atkinson_Hyperlegible_Next, Schibsted_Grotesk } from "next/font/google";
import "./globals.css";

const titulo = Schibsted_Grotesk({ variable: "--fonte-titulo", subsets: ["latin"] });
// Atkinson Hyperlegible: desenhada para leitura difícil, como celular sob sol forte
const texto = Atkinson_Hyperlegible_Next({ variable: "--fonte-texto", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "AgroIA: lavoura no mapa, dúvidas com fonte", template: "%s | AgroIA" },
  description:
    "Desenhe talhões sobre imagem de satélite, registre safras e tire dúvidas sobre soja, milho, café, cana e laranja com a publicação da Embrapa e a página citadas.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="pt-BR" data-scroll-behavior="smooth" className={`${titulo.variable} ${texto.variable} h-full antialiased`}>
      <body className="min-h-full">{children}</body>
    </html>
  );
}
