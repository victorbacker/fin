import Link from "next/link";
import { Button } from "@fin/ui";

export function PlanCard(props: {
  name: string;
  price: string;
  description: string;
  highlights: string[];
  cta: string;
  href: string;
  featured?: boolean;
}) {
  return (
    <article className={`landing-card plan-card ${props.featured ? "featured" : ""}`}>
      {props.featured ? <span className="pill-highlight">Mais escolhido</span> : null}
      <h3>{props.name}</h3>
      <strong>{props.price}</strong>
      <p>{props.description}</p>
      <ul>
        {props.highlights.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <Link href={props.href}>
        <Button variant={props.featured ? "warning" : "primary"}>{props.cta}</Button>
      </Link>
    </article>
  );
}
