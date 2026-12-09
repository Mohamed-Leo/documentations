# Auditing and control-testing playbook

This is an audit-support methodology. An AI cannot issue a signed independent opinion, replace an appointed auditor, obtain external confirmations without approved procedures, or claim audit assurance from arithmetic checks.

## 1 — Planning, risk, assertions

- Understand the legal entity, framework, period, business model, significant streams, related parties, control environment and scope limitations.
- For each material balance and transaction class articulate assertions: **existence/occurrence, completeness, accuracy, valuation, cutoff, rights/obligations, classification, and presentation/disclosure** as relevant.
- Identify inherent/control risks, unusual transactions, management overrides, unauthorized journal entries, round-number journal entries, off-period postings, altered references, duplicate vendor/bank info, unsupported third-party receipts and suspicious reversals.
- Materiality and performance materiality are *engagement-specific* professional judgments; never invent percentage benchmarks as mandatory rules.

## 2 — Evidence quality and audit trail

- Prefer independently obtained, original and authenticated evidence; check source completeness, dates, transaction identifiers and chain of custody. A spreadsheet created by the subject company may need underlying documents.
- Link each check to `workpaper ID → assertion → population → selected items → test steps → source file/page/row → recomputed result → exception → conclusion/reviewer`.
- Evidence evaluation must include **contradictions**, not just favorable supporting pieces; management representations alone rarely substitute for external source evidence.
- Samples are not a 100% population test; specify method, size, selection basis and limitations. A numeric test applied to every CSV row proves only that the exported CSV was tested.

## 3 — Core substantive procedures

| Balance/process | Illustrative control or substantive tests | Important limitation |
|---|---|---|
| Cash | Bank statement → GL, outstanding items, subsequent clearance; check duplicate receipts and transfers | Must verify statement authenticity, authorization and completeness |
| Revenue/AR | Shipping/control transfer, signed invoice, period cutoff, source-to-ledger, receipt trace, customer confirmations where permitted | Amount match alone does not prove a sale or customer debt |
| Purchases/AP | Vendor invoice, receiving evidence, PO/contract, liabilities cutoff, subsequent payment, duplicate vendor/payment check | Missing supplier records can hide liabilities |
| Inventory | Quantity, ownership, receipt/shipment cutoff, cost/NRV checks, physical-count evidence | Shipment Excel alone does not prove physical existence or ownership |
| Journals | Debits=credits, account mapping, period and approver, unusual offsets or weekend entries | A balanced entry can still be fictitious or misclassified |
| FX | Rate source/direction/date, functional-currency treatment, realized/unrealized differences | Customer settlement policy may differ from book FX accounting |
| Tax | Signed returns, tax invoices, statutory rules on relevant dates | Requires current local law and qualified jurisdictional review |

## 4 — Sampling, independent recomputation and escalation

- Use a documented population and sampling method. Select material/unusual items plus an appropriately justified ordinary sample. Do not claim statistical representativeness unless actually implemented.
- Recompute independently from raw sources, not from formulas derived by the same faulty spreadsheet.
- Categorize exceptions by misstatement/risk/evidence gaps; quantify effect and affected periods/currencies; record unresolved matters separately from corrected matters.
- Distinguish fraud **indicators** from a determination of fraud; escalate concerns confidentially.

## 5 — Sign-off and no-release rules

- Sign-off line must remain `Pending human review` until actually signed by an authorized person; do not impersonate a licensed auditor.
- If material evidence, bank tie-outs, or accounting framework choices remain unresolved, outcome cannot be `READY`. State what to obtain, who should confirm and the exact records affected.
- A `READY` control result is only ready for its **defined reviewed scope**; it is not a blanket independent audit opinion.
