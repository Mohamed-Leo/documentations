# Workbook integrity — Excel / CSV / PDF

## Read and reproduce safely

- Preserve original files and hash/checksum if the environment supports it; use a new output filename/version and a cell-level change log.
- Excel: inventory all visible and hidden sheets, tables, filters, merged ranges, named ranges, hidden rows/columns, formulas, comments, pivots, connections and external links. Check dates, locale, comma/decimal separators, leading zeros, text dates and scientific-notation IDs.
- `openpyxl` cannot recalculate spreadsheet formulas; `data_only=True` returns cached results that might be stale. Never describe stale cached values as independently recalculated. Recompute amounts in code or a capable calculation engine.
- Protect formulas and references when inserting rows/columns. Confirm totals cover all rows, including appended shipments or invoices; watch for offset errors and hidden exclusions.
- For PDF/image bank statements, prioritize direct text extraction and bank exports; visually verify questionable or low-quality items. OCR may change digits and separators. Keep page/line references and mark uncertain transcriptions.
- Use workbook formulas only for *transparent automatic* calculations, not manual hidden totals. Re-check formula/result alignment at rounding boundaries.

## Release controls

1. Source workbook sheet and row counts confirmed.
2. No unintended edits or removed sheets; no changed invoice IDs, rates, amounts, comments or formatting outside scope.
3. All affected formulas, sum ranges, summaries, external links and references checked.
4. Independent spot checks from original transactions AND grand totals/control balances performed and documented.
5. Source-to-output field/row mapping, exceptions and modification history attached.
6. If the workbook cannot be recalculated/rendered or the export is partial, disclose that and prevent an unqualified `READY`.

## Example audit log columns

`timestamp,workbook,sheet,cell,original_value,new_value,reason,source_ref,approved_by,validated_by`

Never populate `approved_by`/`validated_by` with fictional people.
