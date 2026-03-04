"use client";

import { useMemo, useState } from "react";

type BankItem = {
  slug: string;
  name: string;
  short: string;
};

const BANKS: BankItem[] = [
  { slug: "nubank", name: "Nubank", short: "NU" },
  { slug: "santander", name: "Santander", short: "SAN" },
  { slug: "sicoob", name: "Sicoob", short: "SIC" },
  { slug: "bradesco", name: "Bradesco", short: "BRA" },
  { slug: "itau", name: "Itaú", short: "IT" },
  { slug: "banco-do-brasil", name: "Banco do Brasil", short: "BB" },
  { slug: "caixa", name: "Caixa Econômica", short: "CX" },
  { slug: "pagbank", name: "PagBank", short: "PG" },
  { slug: "picpay", name: "PicPay", short: "PP" },
  { slug: "inter", name: "Inter", short: "IN" },
  { slug: "sicredi", name: "Sicredi", short: "SCR" },
];

function BankChip(props: { bank: BankItem; useImage: boolean; onImageError: () => void }) {
  return (
    <li className="bank-chip" role="listitem" aria-label={props.bank.name}>
      {props.useImage ? (
        <img
          src={`/banks/${props.bank.slug}.svg`}
          alt={`Logo ${props.bank.name}`}
          className="bank-logo"
          loading="lazy"
          onError={props.onImageError}
        />
      ) : (
        <span className="bank-fallback-mark" aria-hidden="true">
          {props.bank.short}
        </span>
      )}
      <span>{props.bank.name}</span>
    </li>
  );
}

export function BankLogoMarquee() {
  const [imageDisabled, setImageDisabled] = useState<Record<string, boolean>>({});
  const doubled = useMemo(() => [...BANKS, ...BANKS], []);

  return (
    <div className="bank-marquee" aria-label="Carrossel de bancos compatíveis">
      <ul className="bank-track" role="list">
        {doubled.map((bank, index) => (
          <BankChip
            key={`${bank.slug}-${index}`}
            bank={bank}
            useImage={!imageDisabled[bank.slug]}
            onImageError={() => setImageDisabled((prev) => ({ ...prev, [bank.slug]: true }))}
          />
        ))}
      </ul>
    </div>
  );
}
