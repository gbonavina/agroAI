import { Navegacao } from "@/components/app/navegacao";

export default function LayoutApp({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-svh flex-col">
      <Navegacao />
      <div className="min-h-0 flex-1">{children}</div>
    </div>
  );
}
