import csv
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal


@dataclass
class ParsedTransaction:
    date: datetime
    description: str
    amount: Decimal
    tx_type: str
    account_id: str | None
    bank_name: str | None
    account_masked: str | None
    normalized_description: str
    dedup_key: str


def normalize_description(raw: str) -> str:
    normalized = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return " ".join(normalized.lower().split())


def mask_account(account_id: str | None) -> str | None:
    if not account_id:
        return None
    cleaned = re.sub(r"\D", "", account_id)
    if len(cleaned) <= 4:
        return cleaned
    return f"****{cleaned[-4:]}"


def build_dedup_key(
    tenant_id: str,
    tx_date: datetime,
    amount: Decimal,
    normalized_description: str,
    account_id: str | None,
) -> str:
    base = f"{tenant_id}|{tx_date.date().isoformat()}|{amount.quantize(Decimal('0.01'))}|{normalized_description}|{account_id or ''}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def parse_csv(content: bytes, tenant_id: str, bank_name: str | None = None, account_id: str | None = None) -> list[ParsedTransaction]:
    decoded = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(decoded))
    rows: list[ParsedTransaction] = []

    for row in reader:
        date_raw = row.get("date") or row.get("data") or row.get("dt")
        description = row.get("description") or row.get("descricao") or ""
        amount_raw = row.get("amount") or row.get("valor") or row.get("value")

        if not date_raw or not description or not amount_raw:
            continue

        tx_date = _parse_date(date_raw)
        amount = _parse_amount(amount_raw)
        tx_type = "in" if amount >= 0 else "out"
        normalized = normalize_description(description)
        dedup_key = build_dedup_key(tenant_id, tx_date, amount, normalized, account_id)

        rows.append(
            ParsedTransaction(
                date=tx_date,
                description=description.strip(),
                amount=amount,
                tx_type=tx_type,
                account_id=account_id,
                bank_name=bank_name,
                account_masked=mask_account(account_id),
                normalized_description=normalized,
                dedup_key=dedup_key,
            )
        )

    return rows


def parse_ofx(content: bytes, tenant_id: str, bank_name: str | None = None, account_id: str | None = None) -> list[ParsedTransaction]:
    raw = content.decode("latin-1", errors="ignore")
    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", raw, flags=re.IGNORECASE | re.DOTALL)

    rows: list[ParsedTransaction] = []
    for block in blocks:
        date_raw = _extract_tag(block, "DTPOSTED")
        amount_raw = _extract_tag(block, "TRNAMT")
        name = _extract_tag(block, "NAME")
        memo = _extract_tag(block, "MEMO")
        description = (name or memo or "").strip()

        if not date_raw or not amount_raw or not description:
            continue

        tx_date = _parse_ofx_date(date_raw)
        amount = _parse_amount(amount_raw)
        tx_type = "in" if amount >= 0 else "out"
        normalized = normalize_description(description)
        dedup_key = build_dedup_key(tenant_id, tx_date, amount, normalized, account_id)

        rows.append(
            ParsedTransaction(
                date=tx_date,
                description=description,
                amount=amount,
                tx_type=tx_type,
                account_id=account_id,
                bank_name=bank_name,
                account_masked=mask_account(account_id),
                normalized_description=normalized,
                dedup_key=dedup_key,
            )
        )

    return rows


def _extract_tag(block: str, tag: str) -> str | None:
    match = re.search(rf"<{tag}>([^<\r\n]+)", block, flags=re.IGNORECASE)
    if not match:
        return None
    return match.group(1).strip()


def _parse_ofx_date(value: str) -> datetime:
    head = value[:14]
    return datetime.strptime(head, "%Y%m%d%H%M%S").replace(tzinfo=UTC)


def _parse_date(value: str) -> datetime:
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    raise ValueError(f"Data inválida: {value}")


def _parse_amount(value: str) -> Decimal:
    text = value.strip().replace(" ", "")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    return Decimal(text).quantize(Decimal("0.01"))
