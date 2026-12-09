# Invoice / payment / bank reconciliation contract

## Prove the population before matching

- Obtain source invoice count, bank line count, totals by month/currency, opening balances and customer master keys. Check for omitted sheets, filtered rows, canceled invoices and duplicate files.
- Treat **invoices**, **bank receipts**, **allocations** and **credit notes** as distinct entities. Allocation rows are a bridge and must not be double-counted by joins.
- Source authority: invoice/contract evidence validates invoice; authenticated bank record validates cash movement; a remittance advice, bank reference, client statement, receipt acknowledgement or explicitly signed approval validates invoice attribution.
- Never allocate merely because amounts/dates/names are similar, or based on FIFO, unless a documented user-authorized policy explicitly permits that rule. Output candidate matches separately and do not count them as settled.

## Recommended normalized CSVs (for scripts/accounting_controls.py)

- `invoices.csv`: `invoice_id,customer,currency,amount,source_ref` (all required). Amount = outstanding invoice face **before** the specified payment allocations, in invoice currency. If credits/other payments already affect this base, document exactly how and do not subtract twice.
- `payments.csv`: `payment_id,customer,currency,amount,date,bank_ref,payer_name` (first six required except payer_name). Amount = eligible receipt in original bank currency, before described allocations. Ensure no double imports of the same bank transfer.
- `allocations.csv`: `allocation_id,payment_id,invoice_id,payment_amount,invoice_amount,evidence_ref,fx_rate,fx_rate_evidence_ref,third_party_authorization_ref`. First six headers required. `payment_amount` is in *payment currency*. `invoice_amount` is in *invoice currency*. If different currencies, `fx_rate` means **payment-currency units per 1 invoice-currency unit**. Formula: `payment_amount ≈ invoice_amount × fx_rate`. Require `fx_rate_evidence_ref` for cross-currency allocations and verify rate date/source in the working paper.
- Cross-customer allocation is blocked without `third_party_authorization_ref`; a third-party **payer** name by itself is not proof of invoice attribution.
- All IDs are opaque strings; do not coerce to numbers or remove leading zeros.
- Bank/credit-card fees, withholding and FX gains/losses are **separate entries**, not unexplained shortfalls in the allocation engine.

## Fundamental invariants

For each currency `c` and any entity/period:

- `Σ payment.amount = Σ allocations.payment_amount + Σ unallocated_payment_amount`.
- `Σ invoice.amount = Σ allocations.invoice_amount + Σ open_invoice_amount`.
- `applied_to_invoice ≤ invoice_amount` and `allocated_from_payment ≤ bank_receipt` — every invoice/payment independently, not only portfolio-wide.
- An FX conversion is valid only if currency direction, source, date, contractual rate basis and precision policy are known.
- No one invoice or receipt may silently appear twice in input. Multiple rows referencing the same ID in allocations are allowed, but every allocation must have a unique allocation ID.
- If source credits exist, reconcile them in a separate `credit_note` subledger and adjust opening invoiced balance with a specific source reference **before** using a payment allocation tool. Preserve gross invoice and credit amount in the final workpaper.

## Evidence states

- `VERIFIED`: transaction located at named file/line, documented invoice linkage, recomputed balances, no contradictory evidence.
- `DOCUMENTED_EXCEPTION`: original source explains a difference such as bank charge, withholding, prepayment, rate difference or refund but resolution/entry may remain pending.
- `CANDIDATE`: plausible similarity, no documentary invoice link; do not book.
- `UNALLOCATED`: bank cash confirmed, no approved invoice allocation.
- `UNVERIFIED`: source missing/unreadable/ambiguous; cannot release.

## Evidence-driven matching workflow

1. Normalize client identifiers and aliases with original text and approved mapping.
2. For each bank row, find direct invoice reference and remittance text; otherwise search customer-supplied remittance advice and agreements. One-to-many and many-to-one are acceptable with explicit allocation rows.
3. For third-party receipts verify payer, intended beneficiary, named invoice(s), and authority to attribute them. Escalate ambiguity.
4. For each allocation record bank line ID, invoice ID, date, original currency/amount, rate, invoice-credit amount, discount/credit note separately, evidence citation.
5. Cross-foot bank movement, applied funds, refunds, fees and outstanding balance. Reconcile to independent bank statement and GL control balances.
6. Report unmatched invoices **and** unmatched bank receipts; never force closure to make totals fit.

## Findings and commentary style

Write short, defensible invoice notes: `Paid EUR 3,250.00 — Santander Statement Sep-2026, row 42, 2026-09-13; remittance ref INV-123; allocation A-08.` If evidence does not identify invoice, say `Receipt found; invoice link not yet verified` instead of making an attribution.

## Precision and tolerances

EUR/EGP example: report monetary values to 2 decimal places. Use `Decimal`; record rate to sufficient precision; make rounding boundary explicit. Any 0.01 arithmetic tolerance is for precision comparison **only** and does not authorize unidentified discrepancies, invalid allocations or changes to source amounts.

## Bank-to-cash-ledger CSV check

- `bank.csv`: `bank_txn_id,date,account,currency,amount,direction,source_ref`.
- `cash-ledger.csv`: `ledger_txn_id,date,account,currency,amount,direction,source_ref`.
- `bank-matches.csv`: `match_id,bank_txn_id,ledger_txn_id,amount,evidence_ref`.
- Amounts are positive. `direction` must be `IN` or `OUT` from the bank account's perspective, and `account` is the same canonical bank/cash account identifier in both sources. Match direction, account and currency; do not mix them. Supports partial, many-to-one and one-to-many matches, tracking every residual.
- Bank `source_ref` must identify a specific authenticated statement row; ledger `source_ref` the specific ledger line. A nonempty text reference is not independent proof of authenticity: inspect originals separately.
- Control check: each source amount ≥ sum of mapped allocations; bank and ledger unmatched balances are separately displayed. Valid timing differences or in-transit items can remain, but must be explicitly investigated in the final bank-reconciliation working paper. Source CSV may omit bank opening/closing balances, which the script cannot independently infer.
