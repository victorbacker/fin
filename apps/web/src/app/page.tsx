import Link from "next/link";
import { Button, Chip } from "@fin/ui";
import { BankLogoMarquee } from "../components/landing/BankLogoMarquee";
import { FeatureCard } from "../components/landing/FeatureCard";
import { StepCard } from "../components/landing/StepCard";
import { PlanCard } from "../components/landing/PlanCard";
import { TestimonialCard } from "../components/landing/TestimonialCard";
import { FAQAccordion } from "../components/landing/FAQAccordion";

const FAQ_ITEMS = [
  {
    question: "É seguro conectar meus extratos?",
    answer:
      "Sim. Trabalhamos com ambiente seguro, boas práticas de proteção de dados e acesso restrito por conta.",
  },
  {
    question: "Quais formatos de importação são suportados?",
    answer:
      "Você pode importar PDF, OFX e CSV. A plataforma organiza os lançamentos e facilita a conciliação.",
  },
  {
    question: "Consigo criar regras personalizadas?",
    answer:
      "Sim. É possível criar regras com combinações avançadas (ANY/ALL) por palavras-chave e padrões de transação.",
  },
  {
    question: "A solução atende MEI e operação profissional?",
    answer:
      "Sim. O plano Pro/MEI oferece recursos para operação financeira mais avançada e visão gerencial completa.",
  },
  {
    question: "Existe período de teste?",
    answer: "Sim, você pode testar grátis e validar se o fluxo se encaixa no seu dia a dia.",
  },
];

export default function HomePage() {
  return (
    <div className="landing-page">
      <header className="landing-header">
        <div className="landing-container header-inner">
          <Link href="/" className="brand">
            <span className="brand-mark" aria-hidden="true">
              RV
            </span>
            <strong>RentabilVest</strong>
          </Link>

          <nav aria-label="Navegação da landing" className="header-nav">
            <a href="#como-funciona">Como funciona</a>
            <a href="#funcionalidades">Funcionalidades</a>
            <a href="#planos">Planos</a>
            <a href="#faq">FAQ</a>
          </nav>

          <div className="header-actions">
            <Link href="/login">
              <Button variant="ghost">Entrar</Button>
            </Link>
            <Link href="/signup">
              <Button variant="warning">Testar grátis</Button>
            </Link>
          </div>
        </div>
      </header>

      <section className="hero-section">
        <div className="landing-container hero-grid">
          <div>
            <Chip tone="info">Fintech premium para controle financeiro real</Chip>
            <h1>Organize seu dinheiro sem planilha</h1>
            <p>
              Importe extratos em PDF/OFX/CSV, categorize movimentações, crie regras inteligentes e acompanhe tudo em
              um dashboard claro e confiável.
            </p>
            <div className="hero-actions">
              <Link href="/signup">
                <Button>Começar agora</Button>
              </Link>
              <Link href="/demo">
                <Button variant="ghost">Ver demonstração</Button>
              </Link>
            </div>
            <ul className="hero-benefits">
              <li>Segurança com estrutura profissional</li>
              <li>Privacidade e organização por conta</li>
              <li>Economia de tempo com automação</li>
            </ul>
          </div>

          <div className="hero-mockup" aria-label="Prévia do dashboard">
            <div className="mock-top">
              <strong>Resumo financeiro</strong>
              <Chip tone="entry">+12,4% no mês</Chip>
            </div>
            <div className="mock-stats">
              <article>
                <span>Entradas</span>
                <strong>R$ 18.450,00</strong>
              </article>
              <article>
                <span>Saídas</span>
                <strong>R$ 9.280,00</strong>
              </article>
              <article>
                <span>Saldo</span>
                <strong>R$ 9.170,00</strong>
              </article>
            </div>
            <div className="mock-list">
              <div>
                <span>Assinatura SaaS</span>
                <small>Categoria: Ferramentas</small>
              </div>
              <strong className="money-exit">- R$ 129,90</strong>
            </div>
            <div className="mock-list">
              <div>
                <span>Recebimento cliente</span>
                <small>Categoria: Faturamento</small>
              </div>
              <strong className="money-entry">+ R$ 2.400,00</strong>
            </div>
          </div>
        </div>
      </section>

      <section className="section-block">
        <div className="landing-container">
          <div className="section-head">
            <h2>Compatível com os principais bancos</h2>
            <p>Importe seus dados com um fluxo simples e padronizado para diferentes instituições.</p>
          </div>
          <BankLogoMarquee />
        </div>
      </section>

      <section id="como-funciona" className="section-block">
        <div className="landing-container">
          <div className="section-head">
            <h2>Como funciona</h2>
            <p>Um processo simples em três passos para manter seu financeiro em ordem.</p>
          </div>
          <div className="landing-grid three">
            <StepCard
              step="01"
              icon="⬆"
              title="Importe seus extratos"
              description="Envie seus arquivos em PDF, OFX ou CSV com poucos cliques."
            />
            <StepCard
              step="02"
              icon="⚙"
              title="O sistema organiza"
              description="As transações são categorizadas com regras automáticas e filtros inteligentes."
            />
            <StepCard
              step="03"
              icon="📊"
              title="Você controla decisões"
              description="Visualize indicadores e acompanhe o caixa em um dashboard claro e acionável."
            />
          </div>
        </div>
      </section>

      <section id="funcionalidades" className="section-block soft">
        <div className="landing-container">
          <div className="section-head">
            <h2>Funcionalidades</h2>
            <p>Recursos pensados para rotina financeira pessoal e operação Pro/MEI.</p>
          </div>
          <div className="landing-grid three">
            <FeatureCard icon="📄" title="Importação PDF/OFX/CSV" description="Entrada de extratos em múltiplos formatos com fluxo único." />
            <FeatureCard
              icon="🏷"
              title="Categorização inteligente"
              description="Regras por palavra-chave e aprendizado da sua operação diária."
            />
            <FeatureCard icon="🔎" title="Filtros avançados" description="Busque e refine por período, conta, status e tipo de lançamento." />
            <FeatureCard icon="📈" title="Dashboard financeiro" description="Acompanhe entradas, saídas, saldo e evolução em tempo real." />
            <FeatureCard icon="🧠" title="Regras ANY/ALL" description="Monte condições avançadas para automações precisas e confiáveis." />
            <FeatureCard icon="🔐" title="Segurança e organização" description="Estrutura robusta para manter histórico financeiro consistente." />
          </div>
        </div>
      </section>

      <section className="section-block">
        <div className="landing-container highlight-grid">
          <article className="dark-panel">
            <Chip tone="pending">Diferencial</Chip>
            <h3>Automação de regras para ganhar escala</h3>
            <p>
              Reduza esforço manual com regras de classificação e processos repetíveis. O sistema executa sua lógica e
              mantém consistência no financeiro.
            </p>
            <ul>
              <li>Combinações avançadas de condição</li>
              <li>Padronização por tipo de operação</li>
              <li>Histórico pronto para análise</li>
            </ul>
          </article>

          <article className="landing-card rule-example">
            <h4>Exemplo de regra</h4>
            <p>Quando descrição contém qualquer um:</p>
            <div className="tag-row">
              <Chip tone="info">ifood</Chip>
              <Chip tone="info">uber eats</Chip>
              <Chip tone="info">restaurante</Chip>
            </div>
            <p>Então aplicar:</p>
            <div className="tag-row">
              <Chip tone="exit">Categoria: Alimentação</Chip>
              <Chip tone="pending">Status: Classificado</Chip>
            </div>
            <div className="rule-result">Resultado: 94 lançamentos classificados automaticamente no mês.</div>
          </article>
        </div>
      </section>

      <section className="section-block soft">
        <div className="landing-container">
          <div className="section-head">
            <h2>Depoimentos</h2>
            <p>Resultados reais de quem trocou planilhas por um fluxo profissional.</p>
          </div>
          <div className="landing-grid three">
            <TestimonialCard
              quote="Antes eu gastava horas conciliando tudo na mão. Agora fecho o mês com clareza em poucos minutos."
              name="Mariana Alves"
              role="Autônoma"
            />
            <TestimonialCard
              quote="A automação por regras mudou minha rotina. O dashboard dá visão exata para tomar decisão rápido."
              name="Rafael Lima"
              role="MEI de Serviços"
            />
            <TestimonialCard
              quote="A plataforma passa confiança e organização. Finalmente tenho histórico limpo sem depender de planilha."
              name="Camila Souza"
              role="Consultora Financeira"
            />
          </div>
        </div>
      </section>

      <section id="planos" className="section-block">
        <div className="landing-container">
          <div className="section-head">
            <h2>Planos</h2>
            <p>Escolha o plano ideal para seu momento e evolua sem fricção.</p>
          </div>
          <div className="landing-grid two">
            <PlanCard
              name="Básico"
              price="R$ 49/mês"
              description="Para organizar finanças pessoais com controle e simplicidade."
              highlights={["Importação de extratos", "Dashboard essencial", "Categorias e regras básicas"]}
              cta="Testar Básico"
              href="/signup"
            />
            <PlanCard
              name="Pro/MEI"
              price="R$ 99/mês"
              description="Para operação profissional com automação e visão ampliada."
              highlights={["Regras avançadas ANY/ALL", "Relatórios e filtros avançados", "Suporte prioritário"]}
              cta="Testar Pro/MEI"
              href="/signup"
              featured
            />
          </div>
        </div>
      </section>

      <section id="faq" className="section-block soft">
        <div className="landing-container">
          <div className="section-head">
            <h2>FAQ</h2>
            <p>Perguntas frequentes para você começar com segurança.</p>
          </div>
          <FAQAccordion items={FAQ_ITEMS} />
        </div>
      </section>

      <section className="section-block">
        <div className="landing-container">
          <div className="final-cta">
            <h2>Pronto para ter controle financeiro sem planilha?</h2>
            <p>Comece grátis agora e organize seu financeiro com padrão profissional.</p>
            <div className="hero-actions">
              <Link href="/signup">
                <Button>Testar grátis</Button>
              </Link>
              <Link href="/contact">
                <Button variant="ghost">Falar com suporte</Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="landing-footer">
        <div className="landing-container footer-inner">
          <span>© {new Date().getFullYear()} RentabilVest</span>
          <nav>
            <Link href="/privacy">Privacidade</Link>
            <Link href="/terms">Termos</Link>
            <Link href="/contact">Contato</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
