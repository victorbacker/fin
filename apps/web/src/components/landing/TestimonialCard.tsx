export function TestimonialCard(props: { quote: string; name: string; role: string }) {
  return (
    <article className="landing-card testimonial-card">
      <p className="stars" aria-label="Avaliação 5 estrelas">
        ★★★★★
      </p>
      <blockquote>{props.quote}</blockquote>
      <footer>
        <strong>{props.name}</strong>
        <small>{props.role}</small>
      </footer>
    </article>
  );
}
