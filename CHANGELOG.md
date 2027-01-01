# Changelog

## v0.1.0 — 2027-01-01

- Initial release: offline dadon settlement audit for Bangladeshi fishing
  boats from a trips CSV.
- Trip settlement: seller/buyer arat commission, per-kg charge, trip
  costs, distributable amount, owner/majhi/crew share split, advance
  netting with shortfalls, break-even gross.
- Season ledger per boat: arat total take, season net, loss absorbed,
  dadon taken/repaid/still open.
- Explainable flags, Bangla-digit input, English/Bangla reports,
  text/JSON/CSV output, `--strict` exit code.
- Agent prompts and weekly automation workflow in `prompts/`.
