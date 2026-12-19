import Image from "next/image";
import Link from "next/link";
import { Marca } from "@/components/marca";
import lavoura from "../../../public/imagens/lavoura-brasnorte.webp";

export default function LayoutConta({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-svh lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Link href="/" aria-label="AgroIA, página inicial" className="w-fit">
          <Marca className="text-link" />
        </Link>
        <div className="mx-auto my-auto w-full max-w-sm py-12">{children}</div>
      </main>
      <div className="relative hidden lg:block">
        <Image src={lavoura} alt="" fill preload sizes="58vw" className="object-cover object-[65%_50%]" />
      </div>
    </div>
  );
}
