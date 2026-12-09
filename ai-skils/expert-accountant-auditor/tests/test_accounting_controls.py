"""Regression tests: run python -m unittest discover -s tests -v from skill root."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import accounting_controls as ac


def write_csv(directory, name, fields, rows):
    target = Path(directory) / name
    with target.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return target


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def fixture(self, inv=None, pays=None, allocs=None):
        inv = inv if inv is not None else [dict(invoice_id="0001", customer="C1", currency="EUR", amount="100.00", source_ref="ERP!2")]
        pays = pays if pays is not None else [dict(payment_id="P1", customer="C1", currency="EUR", amount="100.00", date="2026-11-16", bank_ref="BANK!2", payer_name="C1")]
        allocs = allocs if allocs is not None else [dict(allocation_id="A1", payment_id="P1", invoice_id="0001", payment_amount="100.00", invoice_amount="100.00", evidence_ref="REM!2", fx_rate="", third_party_authorization_ref="")]
        for payment in pays:
            payment.setdefault("date", "2026-11-16")
        return (write_csv(self.dir, "invoices.csv", ["invoice_id", "customer", "currency", "amount", "source_ref"], inv),
                write_csv(self.dir, "payments.csv", ["payment_id", "customer", "currency", "amount", "date", "bank_ref", "payer_name"], pays),
                write_csv(self.dir, "allocations.csv", ["allocation_id", "payment_id", "invoice_id", "payment_amount", "invoice_amount", "evidence_ref", "fx_rate", "fx_rate_evidence_ref", "third_party_authorization_ref"], allocs))

    def codes(self, report):
        return {x["code"] for x in report["findings"]}

    def test_valid_exact_allocation(self):
        report = ac.receivables(*self.fixture(), False, False)
        self.assertEqual(report["status"], "READY")
        self.assertEqual(report["control_totals"]["invoice_balances"][0]["open"], "0.00")

    def test_unallocated_payment_is_explicit(self):
        files = self.fixture(allocs=[])
        report = ac.receivables(*files, False, False)
        self.assertEqual(report["status"], "READY_WITH_EXCEPTIONS")
        self.assertIn("UNALLOCATED_RECEIPT", self.codes(report))
        self.assertEqual(report["control_totals"]["payment_balances"][0]["unallocated"], "100.00")

    def test_unallocated_block_when_mandatory(self):
        report = ac.receivables(*self.fixture(allocs=[]), True, False)
        self.assertEqual(report["status"], "BLOCKED")

    def test_duplicate_invoice_blocked(self):
        inv = [dict(invoice_id="0001", customer="C1", currency="EUR", amount="100.00", source_ref="ERP!2") for _ in range(2)]
        report = ac.receivables(*self.fixture(inv=inv), False, False)
        self.assertIn("DUPLICATE_INVOICE", self.codes(report))
        self.assertEqual(report["status"], "BLOCKED")

    def test_missing_evidence_blocked(self):
        a = [dict(allocation_id="A1", payment_id="P1", invoice_id="0001", payment_amount="100.00", invoice_amount="100.00", evidence_ref="", fx_rate="")]
        report = ac.receivables(*self.fixture(allocs=a), False, False)
        self.assertIn("MISSING_ALLOCATION_EVIDENCE", self.codes(report))

    def test_cross_customer_without_authorization(self):
        p = [dict(payment_id="P1", customer="C2", currency="EUR", amount="100.00", bank_ref="BANK!2")]
        report = ac.receivables(*self.fixture(pays=p), False, False)
        self.assertIn("CROSS_CUSTOMER", self.codes(report))

    def test_fx_good_and_fx_bad(self):
        p = [dict(payment_id="P1", customer="C1", currency="EGP", amount="6150.00", bank_ref="BANK!2")]
        a = [dict(allocation_id="A1", payment_id="P1", invoice_id="0001", payment_amount="6150.00", invoice_amount="100.00", evidence_ref="REM!2", fx_rate="61.50")]
        a[0]["fx_rate_evidence_ref"] = "Contract-Rates!R3"
        good = ac.receivables(*self.fixture(pays=p, allocs=a), False, False)
        self.assertEqual(good["status"], "READY")
        a[0]["fx_rate"] = "60"
        bad = ac.receivables(*self.fixture(pays=p, allocs=a), False, False)
        self.assertIn("FX_RECONCILIATION_MISMATCH", self.codes(bad))

    def test_overapplied_detected_even_if_total_otherwise_similar(self):
        a = [dict(allocation_id="A1", payment_id="P1", invoice_id="0001", payment_amount="150.00", invoice_amount="150.00", evidence_ref="REM!2")]
        report = ac.receivables(*self.fixture(allocs=a), False, False)
        self.assertIn("PAYMENT_OVERALLOCATED", self.codes(report))
        self.assertIn("INVOICE_OVERAPPLIED", self.codes(report))

    def test_invalid_locale_not_silently_parsed(self):
        inv = [dict(invoice_id="0001", customer="C1", currency="EUR", amount="1.000,00", source_ref="ERP!2")]
        report = ac.receivables(*self.fixture(inv=inv), False, False)
        self.assertIn("INVALID_AMOUNT", self.codes(report))

    def test_balanced_journal(self):
        rows = [dict(entry_id="J1", line_id="L1", date="2026-11-16", currency="EUR", account="Bank", debit="100.00", credit="0.00", source_ref="BANK:2"),
                dict(entry_id="J1", line_id="L2", date="2026-11-16", currency="EUR", account="AR", debit="0.00", credit="100.00", source_ref="INV:2")]
        path = write_csv(self.dir, "journal.csv", ["entry_id", "line_id", "date", "currency", "account", "debit", "credit", "source_ref"], rows)
        self.assertEqual(ac.journal(path)["status"], "READY")
        rows[1]["credit"] = "99.99"
        path = write_csv(self.dir, "journal.csv", ["entry_id", "line_id", "date", "currency", "account", "debit", "credit", "source_ref"], rows)
        self.assertIn("UNBALANCED_ENTRY", self.codes(ac.journal(path)))

    def test_clearance_split(self):
        rows = [dict(payment_id="P1", customer="C1", date="2026-11-16", amount_egp="310000.00", clearance_paid_egp="140000.00", rate_egp_per_eur="61.50", rate_evidence_ref="CONTRACT!R7", bank_ref="BANK!2", clearance_evidence_ref="REL!2", container_refs="CNT100")]
        path = write_csv(self.dir, "receipts.csv", list(rows[0]), rows)
        report = ac.clearance(path)
        self.assertEqual(report["status"], "READY")
        result = report["control_totals"]["receipt_splits"][0]
        self.assertEqual(result["goods_egp"], "170000.00")
        self.assertEqual(result["goods_eur"], "2764.23")

    def test_clearance_exceeds_cash_blocked(self):
        rows = [dict(payment_id="P1", customer="C1", date="2026-11-16", amount_egp="100.00", clearance_paid_egp="120.00", rate_egp_per_eur="60", rate_evidence_ref="CONTRACT!R7", bank_ref="BANK!2", clearance_evidence_ref="REL!2")]
        path = write_csv(self.dir, "receipts.csv", list(rows[0]), rows)
        self.assertIn("CLEARANCE_EXCEEDS_PAYMENT", self.codes(ac.clearance(path)))

    def test_missing_columns_are_fatal(self):
        path = write_csv(self.dir, "bad.csv", ["amount"], [{"amount": "123"}])
        with self.assertRaises(ac.InvalidInput):
            ac.csv_rows(path, {"invoice_id"})


class BankTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def fixtures(self, matches=True):
        bank = write_csv(self.dir, "bank.csv", ["bank_txn_id", "date", "account", "currency", "amount", "direction", "source_ref"],
                         [dict(bank_txn_id="B1", date="2026-11-16", account="EUR1", currency="EUR", amount="150.00", direction="IN", source_ref="BANK!2")])
        ledger = write_csv(self.dir, "ledger.csv", ["ledger_txn_id", "date", "account", "currency", "amount", "direction", "source_ref"],
                           [dict(ledger_txn_id="L1", date="2026-11-16", account="EUR1", currency="EUR", amount="150.00", direction="IN", source_ref="LEDGER!2")])
        rows = [dict(match_id="M1", bank_txn_id="B1", ledger_txn_id="L1", amount="150.00", evidence_ref="BANK-LEDGER-REF") ] if matches else []
        match = write_csv(self.dir, "matches.csv", ["match_id", "bank_txn_id", "ledger_txn_id", "amount", "evidence_ref"], rows)
        return bank, ledger, match

    def test_bank_full_match(self):
        report = ac.bank_reconcile(*self.fixtures(), True)
        self.assertEqual(report["status"], "READY")
        self.assertEqual(report["control_totals"]["breakdown"][0]["total"], "150.00")

    def test_bank_unmatched_reported_and_blocked_on_request(self):
        report = ac.bank_reconcile(*self.fixtures(matches=False), False)
        self.assertEqual(report["status"], "READY_WITH_EXCEPTIONS")
        self.assertEqual(len(report["control_totals"]["bank_unmatched"]), 1)
        report = ac.bank_reconcile(*self.fixtures(matches=False), True)
        self.assertEqual(report["status"], "BLOCKED")

    def test_duplicate_bank_line_in_payment_register(self):
        c = ControlTests(methodName="test_valid_exact_allocation")
        c.setUp()
        self.addCleanup(c.tearDown) if hasattr(c, "tearDown") else None
        self.addCleanup(c.tmp.cleanup)
        inv = [dict(invoice_id="I1", customer="C", currency="EUR", amount="100.00", source_ref="ERP!2")]
        pays = [dict(payment_id="P1", customer="C", currency="EUR", amount="50.00", date="2026-11-16", bank_ref="BANK!2"),
                dict(payment_id="P2", customer="C", currency="EUR", amount="50.00", date="2026-11-16", bank_ref="BANK!2")]
        allocs = [dict(allocation_id="A1", payment_id="P1", invoice_id="I1", payment_amount="50.00", invoice_amount="50.00", evidence_ref="REM!2"),
                  dict(allocation_id="A2", payment_id="P2", invoice_id="I1", payment_amount="50.00", invoice_amount="50.00", evidence_ref="REM!2")]
        report = ac.receivables(*c.fixture(inv=inv, pays=pays, allocs=allocs), False, False)
        self.assertIn("DUPLICATE_BANK_REF", {x["code"] for x in report["findings"]})



if __name__ == "__main__":
    unittest.main()
