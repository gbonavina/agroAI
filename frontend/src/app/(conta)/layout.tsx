import Image from "next/image";
import Link from "next/link";
import { Marca } from "@/components/marca";
import talhoes from "../../../public/imagens/talhoes-lem.webp";

export default function LayoutConta({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-svh lg:grid-cols-2">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Link href="/" aria-label="AgroIA, página inicial" className="w-fit">
          <Marca className="text-mata" />
        </Link>
        <div className="mx-auto my-auto w-full max-w-sm py-12">{children}</div>
      </main>
      <div className="relative hidden lg:block">
        <Image src={talhoes} alt="" fill preload sizes="50vw" className="object-cover object-left" />
      </div>
    </div>
  );
}
