# Decision Log — EC-018 / ECE-006

This log distinguishes requirements stated in the 10 SECONDS assignment email from our implementation choices. Only BR-01–BR-07 are organiser-defined business rules.

| ID | Date | Topic | Decision | Status |
|---|---|---|---|---|
| D-001 | 2026-12-24 | Language | Use Python 3.10+ and pytest. | Confirmed by team plan |
| D-002 | 2026-12-24 | Requirements baseline | Treat the assignment email as the complete brief: seven business rules and five mandatory edge cases. Do not label derived implementation details as extra official BRs. | Confirmed by source |
| D-003 | 2026-12-24 | Team roles | Member 1 is Devananda Ajith; Member 2 is Sravan N, following the assignment email. Sravan owns core engine/accounting; Devananda owns input/reporting/integration. | Confirmed |
| D-004 | 2026-12-24 | Architecture | Use a small command-line Python program with models, input reader, engine, accounting and reports. Avoid GUI, database, web server and unnecessary frameworks. | Adopted |
| D-005 | 2026-12-24 | Real event ordering | Stable-sort real events by timestamp and original file order. | Design decision; verify with sample files |
| D-006 | 2026-12-24 | Synthetic events | Keep generated expiry, cut-off and idle-timeout events in a min-heap. Before a real event at T, process all synthetic events due at or before T. | Adopted |
| D-007 | 2026-12-24 | Equal-time priority | Process EXPIRY, CUT_OFF, IDLE_TIMEOUT, then real input events in stable source order. | Proposed interpretation; verify expected outputs |
| D-008 | 2026-12-24 | TIME accounting | Track exact shared device-time; settle elapsed time whenever active-session count changes. Round per-session charges upward only for session charging/reporting, not for intermediate shared-balance updates. | Adopted; test E2 and cutoff boundaries |
| D-009 | 2026-12-24 | DATA accounting | Round each USAGE event upward to the next MB, cap deduction at remaining balance, and never allow a negative balance. | Direct implementation of BR-03/BR-06 |
| D-010 | 2026-12-24 | Idle timeout | LOGIN establishes initial activity time; valid USAGE refreshes it; timeout is last activity + 10 minutes. Use a session version token to ignore stale scheduled timeouts. | Direct implementation of BR-05 plus implementation detail |
| D-011 | 2026-12-24 | Input/output contract | Do not guess file columns, timestamp syntax or exact output wording. Keep parser/reporter isolated until Week 2 sample and visible expected files arrive. | Open dependency |
| D-012 | 2026-12-24 | Stretch goals | Defer combined vouchers and two-location revenue split until all mandatory requirements pass. | Adopted |
| D-013 | 2026-12-24 | Repository name | Required name is EC-018-ECE-006; current GitHub repository name still has a leading hyphen and must be renamed manually. | Action required |
| D-014 | 2026-12-24 | Approval | Organiser update says no mentor approval is required before implementation. Proceed with implementation and validate against the supplied brief and Week 2 expected outputs. | Confirmed by user update |

## Open items when Week 2 sample files arrive

- Exact input files, headers, column order and command syntax.
- Timestamp format, time zone and precision.
- Whether input rows may be out of order and the expected handling.
- End-of-day boundary and open-session treatment.
- Exact session-log/report layout, error strings and decimal formatting.
- Any evaluator-specific validation precedence not stated in the email.

## Change entry template

| ID | Date | Topic | Decision / change | Status | Evidence / follow-up |
|---|---|---|---|---|---|
| D-___ | YYYY-MM-DD |  |  | Proposed / Confirmed / Rejected / Superseded |  |
