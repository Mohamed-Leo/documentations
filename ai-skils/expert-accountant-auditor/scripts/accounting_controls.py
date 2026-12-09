#!/usr/bin/env python3
"""Evidence-first accounting CSV controls. Standard-library only.

Usage:
  python scripts/accounting_controls.py journal --input journal.csv --output report.json
  python scripts/accounting_controls.py receivables --invoices invoices.csv --payments payments.csv --allocations allocations.csv --output report.json
  python scripts/accounting_controls.py clearance --input receipts.csv --output report.json
  python scripts/accounting_controls.py bank --bank bank.csv --ledger cash-ledger.csv --matches bank-matches.csv --output report.json

Control checks are not an accounting opinion. No source inputs are modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

AMOUNT_RE = re.compile(r"^[+-]?(?:\d+)(?:\.\d+)?$")
ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
ZERO_UNITS = {"JPY", "KRW", "CLP", "VND", "XOF", "XAF"}
THREE_UNITS = {"BHD", "KWD", "OMR", "JOD", "TND"}


class InvalidInput(Exception):
    """Input CSV cannot be safely parsed or is structurally invalid."""


def units(currency: str) -> int:
    if currency in ZERO_UNITS:
        return 0
    if currency in THREE_UNITS:
        return 3
    return 2


def quantum(currency: str) -> Decimal:
    return Decimal(1).scaleb(-units(currency))


def formatted(value: Decimal, currency: str) -> str:
    return format(value.quantize(quantum(currency), rounding=ROUND_HALF_UP), "f")


def plain(value: Decimal) -> str:
    return format(value, "f")


def new_report(check_type: str, paths: list[Path]) -> dict:
    return {
        "tool": "accounting-controls", "check": check_type, "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "files": [{"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
        "findings": [], "control_totals": {}, "status": "PROVISIONAL",
    }


def issue(report: dict, severity: str, code: str, message: str, **fields) -> None:
    report["findings"].append({"severity": severity, "code": code, "message": message, **fields})


def csv_rows(path: Path, required: set[str]) -> list[dict[str, str]]:
    if not path.is_file():
        raise InvalidInput(f"Missing input file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rd = csv.DictReader(handle)
        if not rd.fieldnames:
            raise InvalidInput(f"Missing header in {path}")
        header = [s.strip() if s is not None else "" for s in rd.fieldnames]
        if len(set(header)) != len(header):
            raise InvalidInput(f"Duplicate header names in {path}: {header}")
        missing = sorted(required.difference(header))
        if missing:
            raise InvalidInput(f"Missing required columns in {path}: {missing}")
        rd.fieldnames = header
        result = []
        for line, row in enumerate(rd, start=2):
            if None in row:
                raise InvalidInput(f"Extra columns / invalid CSV quoting in {path}, row {line}")
            normalized = {k: (v or "").strip() for k, v in row.items()}
            normalized["__row"] = str(line)
            if any(normalized[k] for k in header):
                result.append(normalized)
        return result


def read_currency(report: dict, currency: str, source: str) -> str | None:
    currency = currency.strip().upper()
    if not ISO_CURRENCY_RE.fullmatch(currency):
        issue(report, "HIGH", "INVALID_CURRENCY", "ISO 4217 3-letter currency code required", source=source, value=currency)
        return None
    return currency


def amount(report: dict, raw: str, source: str, currency: str, allow_zero: bool = True) -> Decimal | None:
    if not AMOUNT_RE.fullmatch(raw):
        issue(report, "HIGH", "INVALID_AMOUNT", "Amount must be unambiguous dot-decimal; do not infer locale", source=source, value=raw)
        return None
    try:
        num = Decimal(raw)
    except InvalidOperation:
        issue(report, "HIGH", "INVALID_AMOUNT", "Invalid numeric amount", source=source, value=raw)
        return None
    if not num.is_finite() or num < 0 or (not allow_zero and num == 0):
        issue(report, "HIGH", "AMOUNT_RANGE", "Negative or disallowed zero amount", source=source, value=raw)
        return None
    if num != num.quantize(quantum(currency)):
        issue(report, "HIGH", "EXCESS_PRECISION", "Amount exceeds currency minor units; do not silently round source", source=source, currency=currency, value=raw)
        return None
    return num


def rate_value(report: dict, raw: str, source: str) -> Decimal | None:
    if not AMOUNT_RE.fullmatch(raw):
        issue(report, "HIGH", "INVALID_RATE", "Rate must use dot decimal notation", source=source, value=raw)
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation:
        value = Decimal(0)
    if value <= 0 or not value.is_finite():
        issue(report, "HIGH", "INVALID_RATE", "Rate must be positive and finite", source=source, value=raw)
        return None
    return value


def valid_iso_date(raw: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return False
    try:
        date.fromisoformat(raw)
        return True
    except ValueError:
        return False


def required_key(report: dict, raw: str, source: str, field: str) -> bool:
    if not raw:
        issue(report, "HIGH", "MISSING_KEY", f"Required ID {field} is blank", source=source)
        return False
    return True


def finish(report: dict) -> dict:
    sev = {f["severity"] for f in report["findings"]}
    if sev.intersection({"CRITICAL", "HIGH"}):
        report["status"] = "BLOCKED"
    elif sev:
        report["status"] = "READY_WITH_EXCEPTIONS"
    else:
        report["status"] = "READY"
    report["finding_count"] = len(report["findings"])
    return report


def journal(path: Path) -> dict:
    report = new_report("journal", [path])
    rows = csv_rows(path, {"entry_id", "line_id", "date", "currency", "account", "debit", "credit"})
    totals: dict[tuple[str, str], dict[str, Decimal]] = defaultdict(lambda: {"debit": Decimal(0), "credit": Decimal(0)})
    seen_lines: set[tuple[str, str]] = set()
    for row in rows:
        loc = f"{path.name}:row={row['__row']}"
        entry, line, account = row["entry_id"], row["line_id"], row["account"]
        if not all((required_key(report, value, loc, key) for key, value in (("entry_id", entry), ("line_id", line), ("account", account)))):
            continue
        if (entry, line) in seen_lines:
            issue(report, "HIGH", "DUPLICATE_JOURNAL_LINE", "Journal line ID repeated within the same entry", entry_id=entry, line_id=line, source=loc)
        seen_lines.add((entry, line))
        if not valid_iso_date(row["date"]):
            issue(report, "HIGH", "INVALID_DATE", "Use ISO YYYY-MM-DD", source=loc, value=row["date"])
        currency = read_currency(report, row["currency"], loc)
        if currency is None:
            continue
        debit = amount(report, row["debit"], loc + ":debit", currency)
        credit = amount(report, row["credit"], loc + ":credit", currency)
        if debit is None or credit is None:
            continue
        if (debit > 0) == (credit > 0):
            issue(report, "HIGH", "INVALID_JOURNAL_LINE", "Exactly one of debit/credit must be positive", source=loc)
        totals[(entry, currency)]["debit"] += debit
        totals[(entry, currency)]["credit"] += credit
        if "source_ref" in row and not row["source_ref"]:
            issue(report, "MEDIUM", "MISSING_SOURCE_REF", "Entry line lacks documentary reference", source=loc)
    results = []
    for (entry, currency), data in sorted(totals.items()):
        difference = data["debit"] - data["credit"]
        results.append({"entry_id": entry, "currency": currency, "debit": formatted(data["debit"], currency),
                        "credit": formatted(data["credit"], currency), "difference": formatted(difference, currency)})
        if difference != 0:
            issue(report, "HIGH", "UNBALANCED_ENTRY", "Entry debits do not equal credits in this currency", entry_id=entry,
                  currency=currency, difference=formatted(difference, currency))
    report["control_totals"] = {"journal_lines": len(rows), "entry_currency_balances": results}
    return finish(report)


def receivables(invoice_file: Path, payment_file: Path, alloc_file: Path, require_fully_allocated: bool, require_fully_paid: bool) -> dict:
    report = new_report("receivables", [invoice_file, payment_file, alloc_file])
    invoice_rows = csv_rows(invoice_file, {"invoice_id", "customer", "currency", "amount", "source_ref"})
    payment_rows = csv_rows(payment_file, {"payment_id", "customer", "currency", "amount", "bank_ref", "date"})
    alloc_rows = csv_rows(alloc_file, {"allocation_id", "payment_id", "invoice_id", "payment_amount", "invoice_amount", "evidence_ref"})
    invoices: dict[str, dict] = {}
    payments: dict[str, dict] = {}
    applied_inv: dict[str, Decimal] = defaultdict(Decimal)
    applied_pay: dict[str, Decimal] = defaultdict(Decimal)
    seen_alloc: set[str] = set()
    seen_bank_refs: dict[str, str] = {}
    for row in invoice_rows:
        loc = f"{invoice_file.name}:row={row['__row']}"
        key = row["invoice_id"]
        if not required_key(report, key, loc, "invoice_id"):
            continue
        if key in invoices:
            issue(report, "HIGH", "DUPLICATE_INVOICE", "Duplicate invoice ID", source=loc, invoice_id=key)
            continue
        if not row["customer"]:
            issue(report, "HIGH", "MISSING_CUSTOMER", "Missing customer identifier", source=loc)
            continue
        currency = read_currency(report, row["currency"], loc)
        val = amount(report, row["amount"], loc + ":amount", currency, allow_zero=False) if currency else None
        if val is None:
            continue
        invoices[key] = {"customer": row["customer"], "currency": currency, "amount": val}
        if not row["source_ref"]:
            issue(report, "HIGH", "MISSING_INVOICE_SOURCE", "Invoice lacks documentary source reference", source=loc, invoice_id=key)
    for row in payment_rows:
        loc = f"{payment_file.name}:row={row['__row']}"
        key = row["payment_id"]
        if not required_key(report, key, loc, "payment_id"):
            continue
        if key in payments:
            issue(report, "HIGH", "DUPLICATE_PAYMENT", "Duplicate payment ID", source=loc, payment_id=key)
            continue
        if not row["customer"]:
            issue(report, "HIGH", "MISSING_CUSTOMER", "Missing intended customer", source=loc)
            continue
        currency = read_currency(report, row["currency"], loc)
        val = amount(report, row["amount"], loc + ":amount", currency, allow_zero=False) if currency else None
        if val is None:
            continue
        payments[key] = {"customer": row["customer"], "currency": currency, "amount": val}
        if not row["bank_ref"]:
            issue(report, "HIGH", "MISSING_BANK_REF", "Payment needs an actual bank or cash evidence reference", source=loc, payment_id=key)
        elif row["bank_ref"] in seen_bank_refs:
            issue(report, "HIGH", "DUPLICATE_BANK_REF", "One bank row is represented as multiple payment records; consolidate or verify source grain", source=loc, payment_id=key, other_payment_id=seen_bank_refs[row["bank_ref"]])
        else:
            seen_bank_refs[row["bank_ref"]] = key
        if not valid_iso_date(row["date"]):
            issue(report, "HIGH", "INVALID_DATE", "Payment date must use ISO YYYY-MM-DD", source=loc, value=row["date"])
        if row.get("payer_name", "") and row["payer_name"] != row["customer"]:
            issue(report, "MEDIUM", "THIRD_PARTY_PAYER", "Payer name differs from intended customer; confirm attribution documentation", source=loc, payment_id=key, payer_name=row["payer_name"])
    for row in alloc_rows:
        loc = f"{alloc_file.name}:row={row['__row']}"
        aid = row["allocation_id"]
        if not required_key(report, aid, loc, "allocation_id"):
            continue
        if aid in seen_alloc:
            issue(report, "HIGH", "DUPLICATE_ALLOCATION", "Allocation ID occurs more than once", source=loc, allocation_id=aid)
            continue
        seen_alloc.add(aid)
        p, inv = payments.get(row["payment_id"]), invoices.get(row["invoice_id"])
        if p is None or inv is None:
            issue(report, "HIGH", "ORPHAN_ALLOCATION", "Allocation points to unknown payment or invoice", source=loc,
                  payment_id=row["payment_id"], invoice_id=row["invoice_id"])
            continue
        if not row["evidence_ref"]:
            issue(report, "HIGH", "MISSING_ALLOCATION_EVIDENCE", "Matching amount/date is not documentary invoice linkage", source=loc,
                  allocation_id=aid)
        if p["customer"] != inv["customer"] and not row.get("third_party_authorization_ref", ""):
            issue(report, "HIGH", "CROSS_CUSTOMER", "Cross-customer allocation needs explicit authorization", source=loc,
                  allocation_id=aid, payment_customer=p["customer"], invoice_customer=inv["customer"])
        pa = amount(report, row["payment_amount"], loc + ":payment_amount", p["currency"], allow_zero=False)
        ia = amount(report, row["invoice_amount"], loc + ":invoice_amount", inv["currency"], allow_zero=False)
        if pa is None or ia is None:
            continue
        if p["currency"] == inv["currency"]:
            if pa != ia:
                issue(report, "HIGH", "SAME_CURRENCY_MISMATCH", "Amount applied to invoice must equal consumed payment amount", source=loc, allocation_id=aid)
            if row.get("fx_rate", "") and row["fx_rate"] not in {"1", "1.0", "1.00"}:
                issue(report, "MEDIUM", "UNEXPECTED_FX_RATE", "Unexpected rate on same-currency allocation", source=loc, allocation_id=aid)
        else:
            if not row.get("fx_rate", ""):
                issue(report, "HIGH", "MISSING_FX_RATE", "Cross-currency allocation requires an evidenced FX rate", source=loc, allocation_id=aid)
            else:
                if not row.get("fx_rate_evidence_ref", ""):
                    issue(report, "HIGH", "MISSING_FX_RATE_EVIDENCE", "Cross-currency allocation requires a verifiable rate-source reference", source=loc, allocation_id=aid)
                rate = rate_value(report, row["fx_rate"], loc + ":fx_rate")
                if rate is not None:
                    expected = (ia * rate).quantize(quantum(p["currency"]), rounding=ROUND_HALF_UP)
                    if abs(expected - pa) > quantum(p["currency"]):
                        issue(report, "HIGH", "FX_RECONCILIATION_MISMATCH", "Payment amount does not reconcile to invoice amount × stated rate", source=loc,
                              allocation_id=aid, expected_payment_amount=formatted(expected, p["currency"]), actual_payment_amount=formatted(pa, p["currency"]),
                              rate=plain(rate), rate_direction=f"{p['currency']} per 1 {inv['currency']}")
        applied_pay[row["payment_id"]] += pa
        applied_inv[row["invoice_id"]] += ia
    invoice_balances = []
    payment_balances = []
    for key, inv in sorted(invoices.items()):
        v = applied_inv[key]
        remaining = inv["amount"] - v
        invoice_balances.append({"invoice_id": key, "customer": inv["customer"], "currency": inv["currency"],
                                 "original": formatted(inv["amount"], inv["currency"]), "applied": formatted(v, inv["currency"]),
                                 "open": formatted(remaining, inv["currency"])})
        if remaining < 0:
            issue(report, "HIGH", "INVOICE_OVERAPPLIED", "Allocated invoice amount exceeds invoice amount", invoice_id=key, amount=formatted(-remaining, inv["currency"]))
        elif require_fully_paid and remaining > 0:
            issue(report, "HIGH", "INVOICE_NOT_FULLY_PAID", "Invoice still open, but fully-paid release requested", invoice_id=key,
                  amount=formatted(remaining, inv["currency"]))
    for key, pay in sorted(payments.items()):
        v = applied_pay[key]
        remaining = pay["amount"] - v
        payment_balances.append({"payment_id": key, "customer": pay["customer"], "currency": pay["currency"],
                                 "original": formatted(pay["amount"], pay["currency"]), "allocated": formatted(v, pay["currency"]),
                                 "unallocated": formatted(remaining, pay["currency"])})
        if remaining < 0:
            issue(report, "HIGH", "PAYMENT_OVERALLOCATED", "Applied total exceeds the actual payment", payment_id=key, amount=formatted(-remaining, pay["currency"]))
        elif remaining > 0:
            issue(report, "HIGH" if require_fully_allocated else "MEDIUM", "UNALLOCATED_RECEIPT", "Confirmed cash not assigned to invoice(s)",
                  payment_id=key, amount=formatted(remaining, pay["currency"]))
    inv_summary = defaultdict(lambda: {"invoiced": Decimal(0), "applied": Decimal(0), "open": Decimal(0)})
    pay_summary = defaultdict(lambda: {"received": Decimal(0), "allocated": Decimal(0), "unallocated": Decimal(0)})
    for row in invoice_balances:
        c = row["currency"]
        inv_summary[c]["invoiced"] += Decimal(row["original"])
        inv_summary[c]["applied"] += Decimal(row["applied"])
        inv_summary[c]["open"] += Decimal(row["open"])
    for row in payment_balances:
        c = row["currency"]
        pay_summary[c]["received"] += Decimal(row["original"])
        pay_summary[c]["allocated"] += Decimal(row["allocated"])
        pay_summary[c]["unallocated"] += Decimal(row["unallocated"])
    report["control_totals"] = {
        "invoice_currency_totals": [{"currency": c, **{k: formatted(v, c) for k, v in val.items()}} for c, val in sorted(inv_summary.items())],
        "payment_currency_totals": [{"currency": c, **{k: formatted(v, c) for k, v in val.items()}} for c, val in sorted(pay_summary.items())],
        "source_invoice_rows": len(invoice_rows), "source_payment_rows": len(payment_rows), "source_allocation_rows": len(alloc_rows),
        "valid_invoices": len(invoices), "valid_payments": len(payments),
        "invoice_balances": invoice_balances, "payment_balances": payment_balances,
    }
    return finish(report)



def bank_reconcile(bank_file: Path, ledger_file: Path, matches_file: Path, require_fully_matched: bool) -> dict:
    """Validate evidence-backed bank vs cash-ledger transaction mappings.

    This validates exported populations, not opening/closing bank balances or their authenticity.
    """
    report = new_report("bank", [bank_file, ledger_file, matches_file])
    bank_rows = csv_rows(bank_file, {"bank_txn_id", "date", "account", "currency", "amount", "direction", "source_ref"})
    ledger_rows = csv_rows(ledger_file, {"ledger_txn_id", "date", "account", "currency", "amount", "direction", "source_ref"})
    match_rows = csv_rows(matches_file, {"match_id", "bank_txn_id", "ledger_txn_id", "amount", "evidence_ref"})
    bank: dict[str, dict] = {}
    ledger: dict[str, dict] = {}
    for side, rows, filename, keyfield, bucket in (
        ("bank", bank_rows, bank_file.name, "bank_txn_id", bank),
        ("ledger", ledger_rows, ledger_file.name, "ledger_txn_id", ledger),
    ):
        for row in rows:
            loc = f"{filename}:row={row['__row']}"
            key = row[keyfield]
            if not required_key(report, key, loc, keyfield):
                continue
            if key in bucket:
                issue(report, "HIGH", "DUPLICATE_TRANSACTION", "Transaction ID repeated in same population", source=loc, side=side, transaction_id=key)
                continue
            if not row["account"]:
                issue(report, "HIGH", "MISSING_ACCOUNT", "Bank/cash account required", source=loc)
                continue
            if not row["source_ref"]:
                issue(report, "HIGH", "MISSING_SOURCE_REF", "Source identifier required", source=loc)
            if not valid_iso_date(row["date"]):
                issue(report, "HIGH", "INVALID_DATE", "Date must use ISO YYYY-MM-DD", source=loc, value=row["date"])
            currency = read_currency(report, row["currency"], loc)
            if currency is None:
                continue
            money = amount(report, row["amount"], loc + ":amount", currency, allow_zero=False)
            if money is None:
                continue
            direction = row["direction"].upper()
            if direction not in {"IN", "OUT"}:
                issue(report, "HIGH", "INVALID_DIRECTION", "Direction must be IN or OUT", source=loc)
                continue
            bucket[key] = {"account": row["account"], "currency": currency, "amount": money, "direction": direction}
    seen_matches = set()
    applied_bank: dict[str, Decimal] = defaultdict(Decimal)
    applied_ledger: dict[str, Decimal] = defaultdict(Decimal)
    for row in match_rows:
        loc = f"{matches_file.name}:row={row['__row']}"
        mid = row["match_id"]
        if not required_key(report, mid, loc, "match_id"):
            continue
        if mid in seen_matches:
            issue(report, "HIGH", "DUPLICATE_MATCH", "Duplicate match ID", source=loc, match_id=mid)
            continue
        seen_matches.add(mid)
        b = bank.get(row["bank_txn_id"])
        l = ledger.get(row["ledger_txn_id"])
        if not b or not l:
            issue(report, "HIGH", "ORPHAN_MATCH", "Match references a missing bank or cash-ledger entry", source=loc, match_id=mid)
            continue
        if (b["account"], b["currency"], b["direction"]) != (l["account"], l["currency"], l["direction"]):
            issue(report, "HIGH", "BANK_LEDGER_DIMENSION_MISMATCH", "Account, currency and direction must agree", source=loc, match_id=mid)
        if not row["evidence_ref"]:
            issue(report, "HIGH", "MISSING_MATCH_EVIDENCE", "Match requires a source-specific reference, not an assumed amount match", source=loc, match_id=mid)
        val = amount(report, row["amount"], loc + ":amount", b["currency"], allow_zero=False)
        if val is None:
            continue
        applied_bank[row["bank_txn_id"]] += val
        applied_ledger[row["ledger_txn_id"]] += val
    differences = {"bank_unmatched": [], "ledger_unmatched": []}
    breakdown: dict[tuple[str, str, str, str], Decimal] = defaultdict(Decimal)
    for label, bucket, applied in (("bank", bank, applied_bank), ("ledger", ledger, applied_ledger)):
        for key, record in sorted(bucket.items()):
            unassigned = record["amount"] - applied[key]
            breakdown[(label, record["account"], record["currency"], record["direction"])] += record["amount"]
            if unassigned < 0:
                issue(report, "HIGH", "OVERMATCHED_TRANSACTION", "Matched amount exceeds original transaction", side=label,
                      transaction_id=key, excess=formatted(-unassigned, record["currency"]))
            elif unassigned > 0:
                severity = "HIGH" if require_fully_matched else "MEDIUM"
                issue(report, severity, "UNMATCHED_TRANSACTION", "Transaction not fully matched to the opposing source", side=label,
                      transaction_id=key, amount=formatted(unassigned, record["currency"]))
                differences[label + "_unmatched"].append({"transaction_id": key, "account": record["account"], "currency": record["currency"],
                                                         "direction": record["direction"], "amount": formatted(unassigned, record["currency"])})
    report["control_totals"] = {
        "source_bank_rows": len(bank_rows), "source_ledger_rows": len(ledger_rows), "source_match_rows": len(match_rows),
        "breakdown": [{"source": side, "account": acct, "currency": cur, "direction": direction, "total": formatted(val, cur)}
                      for (side, acct, cur, direction), val in sorted(breakdown.items())],
        **differences,
    }
    return finish(report)

def clearance(path: Path) -> dict:
    report = new_report("clearance", [path])
    rows = csv_rows(path, {"payment_id", "customer", "date", "amount_egp", "clearance_paid_egp", "rate_egp_per_eur", "bank_ref", "clearance_evidence_ref", "rate_evidence_ref"})
    seen: set[str] = set()
    results = []
    gross = Decimal(0)
    clearance_total = Decimal(0)
    goods_egp_total = Decimal(0)
    goods_eur_total = Decimal(0)
    for row in rows:
        loc = f"{path.name}:row={row['__row']}"
        ident = row["payment_id"]
        if not required_key(report, ident, loc, "payment_id"):
            continue
        if ident in seen:
            issue(report, "HIGH", "DUPLICATE_PAYMENT", "Payment ID repeated", payment_id=ident, source=loc)
            continue
        seen.add(ident)
        if not row["customer"]:
            issue(report, "HIGH", "MISSING_CUSTOMER", "Customer is required", source=loc)
        if not valid_iso_date(row["date"]):
            issue(report, "HIGH", "INVALID_DATE", "Use ISO YYYY-MM-DD", source=loc)
        if not row["bank_ref"]:
            issue(report, "HIGH", "MISSING_BANK_REF", "Receipt must tie to a bank/cash record", source=loc)
        if not row["rate_evidence_ref"]:
            issue(report, "HIGH", "MISSING_RATE_EVIDENCE", "Payment-specific FX rate needs an approved source reference", source=loc)
        payment = amount(report, row["amount_egp"], loc + ":amount_egp", "EGP", allow_zero=False)
        clear = amount(report, row["clearance_paid_egp"], loc + ":clearance_paid_egp", "EGP")
        rate = rate_value(report, row["rate_egp_per_eur"], loc + ":rate_egp_per_eur")
        if payment is None or clear is None or rate is None:
            continue
        if clear > payment:
            issue(report, "HIGH", "CLEARANCE_EXCEEDS_PAYMENT", "Clearance cannot exceed receipt cash", source=loc)
            continue
        if clear > 0 and not row["clearance_evidence_ref"]:
            issue(report, "HIGH", "MISSING_CLEARANCE_EVIDENCE", "Clearance split needs a container/contract/release reference", source=loc)
        if clear > 0 and not row.get("container_refs", ""):
            issue(report, "MEDIUM", "MISSING_CONTAINER", "Clearance received but no container reference supplied", source=loc)
        goods = payment - clear
        goods_eur = (goods / rate).quantize(quantum("EUR"), rounding=ROUND_HALF_UP)
        gross += payment
        clearance_total += clear
        goods_egp_total += goods
        goods_eur_total += goods_eur
        results.append({"payment_id": ident, "customer": row["customer"], "amount_egp": formatted(payment, "EGP"),
                        "clearance_collected_egp": formatted(clear, "EGP"), "goods_egp": formatted(goods, "EGP"),
                        "rate_egp_per_eur": plain(rate), "goods_eur": formatted(goods_eur, "EUR"),
                        "container_refs": row.get("container_refs", "")})
    report["control_totals"] = {"source_receipt_rows": len(rows), "valid_split_rows": len(results),
                                "gross_egp": formatted(gross, "EGP"), "clearance_collected_egp": formatted(clearance_total, "EGP"),
                                "goods_egp": formatted(goods_egp_total, "EGP"), "goods_eur_sum_of_rounded_lines": formatted(goods_eur_total, "EUR"),
                                "receipt_splits": results}
    return finish(report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    jp = sub.add_parser("journal", help="Validate journal lines and debit-credit balances")
    jp.add_argument("--input", type=Path, required=True)
    jp.add_argument("--output", type=Path, required=True)
    rp = sub.add_parser("receivables", help="Validate invoice/payment allocations and open balances")
    rp.add_argument("--invoices", type=Path, required=True)
    rp.add_argument("--payments", type=Path, required=True)
    rp.add_argument("--allocations", type=Path, required=True)
    rp.add_argument("--output", type=Path, required=True)
    rp.add_argument("--require-fully-allocated", action="store_true")
    rp.add_argument("--require-fully-paid", action="store_true")
    bp = sub.add_parser("bank", help="Reconcile evidenced bank and cash-ledger transactions")
    bp.add_argument("--bank", type=Path, required=True)
    bp.add_argument("--ledger", type=Path, required=True)
    bp.add_argument("--matches", type=Path, required=True)
    bp.add_argument("--output", type=Path, required=True)
    bp.add_argument("--require-fully-matched", action="store_true")
    cp = sub.add_parser("clearance", help="Split EGP receipt into clearance and EUR goods equivalent")
    cp.add_argument("--input", type=Path, required=True)
    cp.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "journal":
            result = journal(args.input)
        elif args.command == "receivables":
            result = receivables(args.invoices, args.payments, args.allocations, args.require_fully_allocated, args.require_fully_paid)
        elif args.command == "bank":
            result = bank_reconcile(args.bank, args.ledger, args.matches, args.require_fully_matched)
        else:
            result = clearance(args.input)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{result['status']} — {result['finding_count']} findings; report: {args.output}")
        return 2 if result["findings"] else 0
    except (InvalidInput, OSError) as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
