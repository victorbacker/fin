from worker.parser import parse_csv, parse_ofx


def test_parse_csv_transactions() -> None:
    content = "date,description,amount\n2026-03-01,Salario,3000.00\n2026-03-02,Aluguel,-1200.00\n".encode("utf-8")
    rows = parse_csv(content, tenant_id="tenant-1", bank_name="Banco X", account_id="123456")

    assert len(rows) == 2
    assert rows[0].tx_type == "in"
    assert rows[1].tx_type == "out"
    assert rows[1].account_masked == "****3456"


def test_parse_ofx_transactions() -> None:
    ofx = """
<OFX>
<BANKTRANLIST>
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20260301120000
<TRNAMT>-150.45
<NAME>SUPERMERCADO
<MEMO>COMPRA CARTAO
</STMTTRN>
<STMTTRN>
<TRNTYPE>CREDIT
<DTPOSTED>20260302120000
<TRNAMT>500.00
<NAME>TRANSFERENCIA
</STMTTRN>
</BANKTRANLIST>
</OFX>
""".strip().encode("latin-1")

    rows = parse_ofx(ofx, tenant_id="tenant-1", bank_name="Banco Y", account_id="99990000")

    assert len(rows) == 2
    assert rows[0].tx_type == "out"
    assert rows[1].tx_type == "in"
    assert rows[0].dedup_key
