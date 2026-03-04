import type { ReactNode } from "react";

export function StepCard(props: { step: string; icon: ReactNode; title: string; description: string }) {
  return (
    <article className="landing-card step-card">
      <span className="step-pill">{props.step}</span>
      <span className="feature-icon" aria-hidden="true">
        {props.icon}
      </span>
      <h3>{props.title}</h3>
      <p>{props.description}</p>
    </article>
  );
}
