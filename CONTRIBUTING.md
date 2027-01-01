# Contributing

Thanks for helping. The fastest useful contribution is a bug report with a
small, fictional trips CSV that reproduces the problem.

- Keep the core stdlib-only and offline; no network calls, ever.
- Never hardcode a "usual" commission rate, charge or share as truth —
  customs vary by ghat; rates belong in the user's CSV rows.
- Add a test for every behaviour change; run `python -m pytest -q`.
- Sample data must be obviously fictional (no real boat, majhi or crew
  names, no real phone numbers).
- Match the existing style: typed dataclasses, pure functions in
  `core.py`, thin CLI in `cli.py`.
