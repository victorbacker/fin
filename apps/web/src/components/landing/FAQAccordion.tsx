"use client";

import { useState } from "react";

type FAQItem = {
  question: string;
  answer: string;
};

export function FAQAccordion(props: { items: FAQItem[] }) {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <div className="faq-list" role="list">
      {props.items.map((item, index) => {
        const open = openIndex === index;
        return (
          <article className="landing-card faq-item" key={item.question} role="listitem">
            <button
              type="button"
              className="faq-trigger"
              aria-expanded={open}
              onClick={() => setOpenIndex((current) => (current === index ? null : index))}
            >
              <span>{item.question}</span>
              <span aria-hidden="true">{open ? "−" : "+"}</span>
            </button>
            <div className={`faq-content ${open ? "open" : ""}`}>
              <p>{item.answer}</p>
            </div>
          </article>
        );
      })}
    </div>
  );
}
