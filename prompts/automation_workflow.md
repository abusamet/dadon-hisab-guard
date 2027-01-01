# Automation Workflow — Weekly Season Audit

A repeatable weekly loop for an owner, majhi, cooperative or agent
running `dadon-hisab-guard` through a season. No step sends money or
messages anyone without a human approving the exact text.

## Each landing (same day)

1. Majhi/owner sends the landing note (voice or text): kg, gross sale,
   commission %, per-kg charge, fuel/ice/food, dadon taken/repaid,
   advances paid, what owner and crew pool actually received.
2. Append one row to `trips.csv`; back up the previous file with the date.
3. Run the audit and check `RECORDED_MISMATCH` immediately — a mismatch
   is cheapest to settle while the arat slip is still in hand.

## Weekly

```bash
python -m dadon_hisab_guard audit trips.csv --lang bn > weekly-summary.txt
python -m dadon_hisab_guard audit trips.csv --format json > weekly-audit.json
python -m dadon_hisab_guard audit trips.csv --strict   # exit 2 = flags to review
```

4. Human reviews flagged trips: losing trips and commission-on-loss are
   facts to note, not errors; `ADVANCE_EXCEEDS_POOL` and `DADON_OPEN`
   need a decision (carry, adjust next advance, or settle).
5. Send the Bangla summary to owner and majhi only after approval.

## Season end

6. Run the final audit; record dadon still open per boat — that figure is
   next season's opening balance, written down this time.
7. Archive `trips.csv`, the JSON audit and arat slips together per boat.
8. Compare arat total take vs season net across boats before negotiating
   next season's dadon terms — negotiate from the ledger, not memory.
