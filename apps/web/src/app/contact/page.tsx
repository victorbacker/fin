import Link from "next/link";
import { Button, Card } from "@fin/ui";

export default function ContactPage() {
  return (
    <main>
      <Card title="Falar com suporte">
        <p>Nosso time pode ajudar com dúvidas sobre importação, regras e uso da plataforma.</p>
        <div className="row" style={{ marginTop: "1rem" }}>
          <Link href="/signup">
            <Button>Testar grátis</Button>
          </Link>
          <Link href="/login">
            <Button variant="ghost">Entrar e abrir chamado</Button>
          </Link>
        </div>
      </Card>
    </main>
  );
}
