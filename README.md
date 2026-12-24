# EC-018 · ECE-006 — Wi-Fi Hotspot Voucher and Session Accounting Engine

A Python 3.10+ command-file-driven engine for prepaid Wi-Fi hotspot vouchers. It processes LOGIN, LOGOUT and USAGE events, enforces voucher rules, and produces a session log and end-of-day report. There is no GUI.

## Team

| Assignment role | Member | Project ownership |
|---|---|---|
| Member 1 | Devananda Ajith | Input contract, parser, validation, reporting and integration |
| Member 2 | Sravan N | Domain models, voucher/session lifecycle, event engine and accounting |

Both members must contribute from their own GitHub accounts and be able to explain and modify the complete system during the individual viva.

## Technology

- Python 3.10+
- pytest for automated tests
- `decimal.Decimal` for DATA quantities and money
- Standard-library data structures; no GUI, database, web server or unnecessary framework

## Mandatory scope

1. Register voucher types and issue vouchers.
2. Process LOGIN, LOGOUT and USAGE events.
3. Track balances and active device sessions.
4. Enforce 24-hour activation-based validity, TIME/DATA balance rules, concurrency and 10-minute idle timeout.
5. Produce chronological session logs and an end-of-day voucher/revenue report.

The official assignment defines seven business rules (BR-01–BR-07) and five mandatory edge cases (E1–E5). These are the acceptance baseline. Extra implementation decisions are recorded separately in `docs/decision-log.md`; they are not additional organiser-defined business rules.

## Project status — 24 December 2026

- [x] Complete assignment email reviewed as the authoritative brief
- [x] Seven official business rules and five mandatory edge cases identified
- [x] Design document and decision log aligned to the assignment
- [x] Voucher/session domain models and accounting helpers implemented
- [x] Timestamp-ordered event engine implemented
- [x] Automated core tests reported passing (16 tests; rerun before final submission)
- [ ] Official Week 2 sample input and visible expected outputs obtained
- [ ] Input parser and command-file validation implemented against the official format
- [ ] Exact session-log and end-of-day report formatting implemented
- [ ] Byte-for-byte comparison against the 40 visible expected voucher outputs
- [ ] Final PDF, five-minute demo and repository audit

The core engine is available on branch `feature/core-accounting` and is under review in PR #2. It has not yet been merged into the default branch.

## Input/output contract

The assignment email says the sample data and visible expected outputs will be shared during Week 2, but does not specify the exact file columns, timestamp representation, command syntax or output wording. Keep parsing and formatting isolated until those files arrive. Build and test the independent domain/accounting core in the meantime; do not hard-code guessed evaluator output strings.

## Documents

- [Design document](docs/design.md)
- [Decision log](docs/decision-log.md)

## Submission

The deadline separately announced by the organisers is **Saturday, 16 January 2027**. Final repository contents must include the README, design document PDF, test suite, decision log and five-minute demo video link. Reply on the original assignment email thread with subject **EC-018 – Final Submission**.

## Repository naming

The required repository name is `EC-018-ECE-006`. The current GitHub repository is still named `-EC-018-ECE-006`; rename it manually under GitHub **Settings → General → Repository name**.
