# OPTIONAL business-specific profile: importer/exporter, EUR invoices / EGP receipts

**Do not automatically apply this profile.** It is an illustrative operational policy, not IFRS or Egyptian/Polish statutory law. Activate only when the company confirms cash application and contract terms, and reconcile the customer operational subledger separately to the financial GL.

## Policy assumption to confirm

- Some customers have invoices denominated in EUR but settle in EGP at a **customer-agreed rate per payment**.
- A fixed **EGP clearance/release amount per container** may be payable before delivery. The specific amount depends on the container/contract, and some customers pay clearance directly outside the company.
- When a bank receipt includes BOTH clearance and goods proceeds: split the receipt **first** into `clearance_egp_collected` and `goods_egp_collected`; calculate `goods_eur_settlement = goods_egp_collected / agreed_EGP_per_EUR_rate`. Do **not** convert the entire receipt to EUR then subtract clearance again.
- When clearance is paid directly to third parties, record the nature and evidence; do **not** pretend the company received that clearance cash. Whether it is a company expense, reimbursement, agent collection or net settlement is subject to contract/framework.
- Maintain independent running totals for clearance **due**, clearance **collected**, EGP goods receipts, EUR goods credits, EUR outstanding invoice amounts and EGP customer-facing balance under an explicitly approved conversion basis/date.
- A **cleared container** is not necessarily a **paid invoice**; cash receipt, delivery authorization and invoiced goods balance must be tracked separately.

## Example (illustrative numbers; not a company transaction)

EGP receipt 310,000.00; evidenced clearance component EGP 140,000.00; goods component EGP 170,000.00; agreed settlement rate 61.50 EGP for 1 EUR:

`goods_EUR = (310000.00 - 140000.00) / 61.50 = 2764.23 EUR` (rounded to 2 decimals).

If you instead convert the entire EGP 310,000 and subtract EGP 140,000 later, you may misstate EUR applied or double-count a charge. Do not allocate the EUR credit to a particular invoice without a remittance/authorized linkage.

## Input contract for clearance CLI

`receipts.csv`: `payment_id,customer,date,amount_egp,clearance_paid_egp,rate_egp_per_eur,bank_ref,clearance_evidence_ref,container_refs`

All fields except `container_refs` required. `clearance_paid_egp` must be between 0 and amount; >0 requires `clearance_evidence_ref`. FX rate >0, with nonblank `rate_evidence_ref`, and must match an approved contract/payment-specific source in the workpaper. A customer who pays clearance outside the company has 0 collected by the company **unless** company source evidence proves otherwise. Include `container_refs` to make a per-container release/payment check possible; missing refs for positive clearance remain a documented exception.

## Operational account-statement outputs

- Container number(s), goods price/invoice EUR, clearance EGP due, clearance received EGP, per-bank-payment date/gross EGP/clearance EGP/net EGP/rate/net EUR, verified invoice application and remaining EUR.
- When an EGP remaining balance is needed, supply the agreed **basis and rate**; do not silently use a spot FX rate or old average. Label as indicative if not contractually due in EGP.
- Reconcile both clearance control account and goods/AR subledger independently; a combined gross sum is insufficient.
