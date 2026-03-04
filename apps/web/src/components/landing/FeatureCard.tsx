import type { ReactNode } from "react";

export function FeatureCard(props: { icon: ReactNode; title: string; description: string }) {
  return (
    <article className="landing-card feature-card">
      <span className="feature-icon" aria-hidden="true">
        {props.icon}
      </span>
      <h3>{props.title}</h3>
      <p>{props.description}</p>
    </article>
  );
}
