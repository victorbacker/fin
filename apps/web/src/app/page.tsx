import Link from "next/link";
import { Card, Button, Chip } from "@fin/ui";

export default function HomePage() {
  return (
    <main>
      <Card title="Fin SaaS">
        <p>Controle financeiro PF e MEI/PRO com fluxo real de autenticação e multi-tenant.</p>
        <div className="row">
          <Chip tone="entry">Entrada</Chip>
          <Chip tone="exit">Saída</Chip>
          <Chip tone="pending">Pendente</Chip>
        </div>
        <div className="row" style={{ marginTop: "1rem" }}>
          <Link href="/login"><Button>Entrar</Button></Link>
          <Link href="/register"><Button variant="ghost">Cadastrar</Button></Link>
          <Link href="/dashboard"><Button variant="warning">Dashboard</Button></Link>
          <Link href="/imports"><Button variant="ghost">Importar</Button></Link>
          <Link href="/inbox"><Button variant="ghost">Inbox</Button></Link>
        </div>
      </Card>
    </main>
  );
}
