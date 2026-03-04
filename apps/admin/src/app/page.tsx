import Link from "next/link";
import { Button, Card } from "@fin/ui";

export default function AdminRootPage() {
  return (
    <main className="admin-dashboard">
      <aside>
        <Card title="Menu">
          <div className="menu-list">
            <Link href="/login"><Button variant="ghost">Acessar</Button></Link>
            <Link href="/"><Button variant="ghost">Visão geral</Button></Link>
            <Link href="/"><Button variant="ghost">Usuários</Button></Link>
            <Link href="/"><Button variant="ghost">Auditoria</Button></Link>
          </div>
        </Card>
      </aside>

      <section className="admin-content">
        <Card title="Dashboard">
          <p>Painel administrativo com RBAC e auditoria.</p>
        </Card>

        <div className="admin-grid">
          <Card title="Contas ativas">
            <p>128</p>
          </Card>
          <Card title="Acessos hoje">
            <p>42</p>
          </Card>
          <Card title="Alertas">
            <p>3 pendentes</p>
          </Card>
        </div>
      </section>
    </main>
  );
}
