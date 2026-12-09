# Accounting playbooks

## Universal accounting foundation

- Assert **entity / period / framework / functional currency / source register / cut-off** before processing.
- Maintain the chart of accounts and consistent account mapping. Check accounting equation: assets = liabilities + equity. Review posting to correct natural debit/credit balances and subsidiary ledgers.
- Prefer transaction-to-ledger reconciliation: source documents → journals → GL → subledgers → trial balance → financial statements; verify control account ties.
- Never infer that an invoice is paid from revenue recognition or vice versa. A receivable, prepayment, revenue, customer deposit, credit note, fee, expense and cash are distinct.
- For a proposed adjustment supply: entry ID, period, accounts, currency, signed debit/credit, amount, rationale, approval needed and evidence. Never post without authorization.

## Month/quarter/year end closing

1. Freeze the cut-off population and identify post-close entries, backdating and versions.
2. Bank and cash reconciliations, outstanding lodgements, transfers in transit, bank fees and FX.
3. AR/AP aged detail to control accounts; intercompany balances and third-party confirmations where applicable.
4. Prepayments/accruals, unbilled revenues, deferred revenue, provisions, payroll, depreciation and amortization, current/deferred tax when applicable.
5. Inventory quantities, valuation and write-downs; cost of goods sold; goods in transit; consignment/returns.
6. Foreign currency recognition, settlement gains/losses and closing remeasurement per applicable framework.
7. Trial balance → statements; every movement explained. Compare to prior month and budget for unexpected movements. Disclose adjustments and unadjusted differences.
8. Human approval: preparer/reviewer identity, date and final period lock (never fake sign-off).

## Receivables and payables

- Maintain invoice original, taxable/gross/net, adjustments and credit notes, due date, client/supplier identity, contract currency and payment references.
- Calculate open balance = invoice face amount + authorized debit notes - valid credit notes - applied receipts (in invoice currency), with sign conventions explicit.
- Preserve per-payment rate/amount, refund or reversal; distinguish cash received from amount credited to invoice when bank fees, withholding or discounts apply.
- Do not net balances across different legal entities/customers without approved right of set-off.
- Aging should use a defined report date; dispute, retention and unapplied cash separately.
- Invoices may legitimately be paid in installments or one receipt may cover many invoices: allocations are separate transaction-grain rows.

## Revenue and inventory

- Before IFRS 15 treatment establish customer contract, deliverables/performance obligations, price/variable consideration, control transfer and return/discount terms; only then determine timing of revenue recognition.
- For inventory assess costs, physical quantity, ownership/rights, condition, cut-off, shipping terms, freight/handling and net realizable value under applicable standards.
- Shipment/container records support logistics; they do not alone prove transfer of control, completed sale or receipt of cash.
- Recalculate line `quantity × unit_price` at stated currency/units, taxes/discounts separately; verify sum of lines and quantity control totals.

## Foreign currency

- Define ISO currency for **every monetary value**, exchange-rate orientation (e.g. `EGP per 1 EUR`), rate date, source/approval, and operation (`EGP ÷ EGP/EUR = EUR`).
- Separate (a) original foreign-currency transaction, (b) functional-currency recognition, (c) cash settlement, (d) closing remeasurement, and (e) customer-facing operational balance conversion.
- Use `Decimal` (or equivalent fixed precision); retain unrounded intermediate values when appropriate; round at a **declared boundary** under policy. Show residual from per-line vs grand-total rounding.
- Recognized foreign-exchange gains/losses require book carrying amount and applicable rates; do not equate every conversion discrepancy to a gain/loss automatically.

## Tax and compliance

- Tax/VAT/withholding/payroll/transfer-pricing treatment requires specific jurisdiction, entity and effective date. If any absent, give a conditional worksheet and list what official guidance must be checked. No guessed statutory rates.
- Keep regulatory reporting distinctly labeled from internal management accounts; never say an informal reconciliation proves tax compliance.

## Materiality and approvals

- Do not assume a single numerical tolerance equals audit materiality. A 0.01 rounding tolerance is a computational unit check only; it does not override qualitative significance, policy errors, fraud red flags or statutory requirements.
- Obtain documented approval for manual write-offs, discounts, netting, third-party allocations and all material period-end journals.

## Journal-control tool currency assumption

The bundled `journal` command expects `currency` to identify the **book/posting currency of the debit/credit amounts**; each `(entry_id, currency)` partition should balance. For journals whose debit/credit values are in a separately reported **functional currency**, supply that currency consistently instead. Do **not** feed an original-transaction-currency code paired with functional-currency amounts or assume the tool can validate cross-currency conversion postings without a documented translated ledger and FX accounts.
