# Decision Log — EC-018 / ECE-006

This file records decisions, assumptions, clarifications and changes made during the project. Do not silently convert an assumption into a confirmed requirement.

| ID | Date | Topic | Decision / current position | Status | Evidence / follow-up |
|---|---|---|---|---|---|
| D-001 | 2026-12-24 | Implementation language | Python 3.10+ with pytest. | Planned | Confirmed in Week 1 design |
| D-002 | 2026-12-24 | Event ordering | One priority queue ordered by timestamp, priority and sequence; synthetic events at or before a real event timestamp are processed first. | Proposed | Mentor review required |
| D-003 | 2026-12-24 | Equal-time priority | EXPIRY, CUT_OFF, IDLE_TIMEOUT, then real input events in stable source order. | Proposed | Confirm against organiser specification |
| D-004 | 2026-12-24 | Idle timeout | Ten minutes after last qualifying activity; stale timeout entries are invalidated with session version tokens. | Proposed | Confirm whether USAGE is the only activity reset beyond LOGIN |
| D-005 | 2026-12-24 | Voucher validity | First successful LOGIN activates the voucher; validity ends at activation + 24 hours. | Proposed | Q1: confirm exact boundary |
| D-006 | 2026-12-24 | TIME accounting | Aggregate concurrent device-time against one shared balance; use exact elapsed time and cap rounded session charges at purchased quantity. | Proposed | Q2: confirm fractional-minute semantics |
| D-007 | 2026-12-24 | DATA accounting | Deduct rounded-up usage per event, capped at remaining balance; never permit a negative balance. | Proposed | Confirm rounding convention and precision |
| D-008 | 2026-12-24 | Input ordering | Stable-sort out-of-order rows by timestamp and emit a warning. | Proposed | Q3: confirm expected behaviour |
| D-009 | 2026-12-24 | End-of-day | Process due synthetic events, close remaining sessions with END_OF_DAY, then report. | Proposed | Q4: confirm end-of-day instant |
| D-010 | 2026-12-24 | No-session errors | Use LOGOUT_NO_SESSION and USAGE_NO_SESSION as logical error identifiers. | Proposed | Q5: confirm exact output wording |
| D-011 | 2026-12-24 | MAC across vouchers | Same MAC may be active under different voucher IDs unless the official brief says otherwise. | Assumption | Q6: ask organisers |
| D-012 | 2026-12-24 | Input/output contract | Do not implement guessed parser or reporter formats. | Open | Q7: obtain exact Week 2 specification |
| D-013 | 2026-12-24 | Team ownership | Sravan N owns core engine; Devananda Ajith owns input, validation and reporting modules. | Planned | Both members to confirm |
| D-014 | 2026-12-24 | Repository name | Required name is EC-018-ECE-006; current repository still has a leading hyphen. | Open | Rename manually in GitHub settings |

## Change entry template

| ID | Date | Topic | Decision / change | Status | Evidence / follow-up |
|---|---|---|---|---|---|
| D-___ | YYYY-MM-DD |  |  | Proposed / Confirmed / Rejected / Superseded |  |
