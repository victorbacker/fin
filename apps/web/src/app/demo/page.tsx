import Link from "next/link";
import { Button, Card, Chip } from "@fin/ui";

export default function DemoPage() {
  return (
    <main>
      <Card title="Demonstração RentabilVest">
        <p>
          Veja como funciona: você importa o extrato, revisa categorias, aplica regras e acompanha tudo em um painel
          claro.
        </p>
        <div className="row">
          <Chip tone="info">Importação PDF/OFX/CSV</Chip>
          <Chip tone="pending">Regras automáticas</Chip>
          <Chip tone="entry">Dashboard em tempo real</Chip>
        </div>
        <div className="row" style={{ marginTop: "1rem" }}>
          <Link href="/signup">
            <Button>Testar grátis</Button>
          </Link>
          <Link href="/login">
            <Button variant="ghost">Entrar</Button>
          </Link>
        </div>
      </Card>
    </main>
  );
}
