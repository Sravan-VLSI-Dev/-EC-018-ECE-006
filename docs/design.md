# EC-018 · ECE-006
# Wi-Fi Hotspot Voucher and Session Accounting Engine
## Week 1 Design Document

| Field | Details |
|---|---|
| Team ID | EC-018 |
| Assignment | ECE-006 |
| Language | Python 3.10+ |
| Test framework | pytest |
| Member 1 | Devananda Ajith |
| Member 2 | Sravan N |
| Brief source | Complete assignment email from 10 SECONDS |
| Design status | Implementation-ready core design; input/output adapter awaits Week 2 sample files |

## 1. Purpose

Build a command-file-driven engine for a campus or cafe Wi-Fi operator. The program registers voucher types, issues vouchers, processes timestamped LOGIN, LOGOUT and USAGE events, enforces voucher/session limits, and prints a session log and end-of-day voucher report. A graphical interface is explicitly out of scope.

The assignment email is the authoritative requirements source. It defines seven business rules (BR-01–BR-07), five mandatory edge cases (E1–E5), and two optional stretch goals. This design does not promote extra assumptions into official business rules.

## 2. Scope

### Mandatory
- Register voucher types with code prefix, TIME or DATA type, quantity, price and maximum concurrent devices.
- Issue vouchers from registered types.
- Process LOGIN, LOGOUT and USAGE events containing voucher, device MAC, timestamp and MB usage where applicable.
- Track voucher balance and active device sessions.
- Reject invalid logins with reason codes.
- Apply activation-based 24-hour validity, shared TIME accounting, DATA accounting, concurrency and idle timeout.
- Print a time-ordered session log and end-of-day voucher report, including revenue and unused issued vouchers.

### Optional stretch goals — defer until mandatory acceptance passes
- Combined vouchers, where time or data exhaustion ends access first.
- Operator-level daily revenue split across two locations.

## 3. Official Business Rule Register

| ID | Official rule | Acceptance focus |
|---|---|---|
| BR-01 | A voucher's 24-hour validity window starts at its first successful LOGIN, not at issue; logins after the window are rejected as EXPIRED. | First successful login activates; boundary at activation + 24 hours is tested. |
| BR-02 | TIME minutes are consumed from LOGIN to LOGOUT per device, summed across devices; a session that would exceed the balance is cut at the exact minute the balance hits zero. | One shared balance; concurrent device-time is summed; cut-off closes affected active sessions. |
| BR-03 | DATA MB from USAGE events are deducted; when remaining MB reaches zero all sessions on that voucher end at that event's timestamp. | Per-event deduction; cap at remaining balance; close every session at zero. |
| BR-04 | At most N devices from the voucher type may be logged in at once; an extra LOGIN is rejected as DEVICE_LIMIT; the same MAC logging in twice is ignored. | Enforce active-session count and idempotent duplicate LOGIN handling. |
| BR-05 | A device with no USAGE event for 10 minutes is logged out automatically at last activity + 10 minutes, and TIME vouchers stop consuming from then. | Deadline is based on LOGIN/last valid USAGE; stale deadlines must not close refreshed sessions. |
| BR-06 | Time is charged in whole minutes rounded up per session; data is charged per event rounded up to the next MB. | Keep exact internal accounting separate from presentation/billing rounding. |
| BR-07 | Revenue counts a voucher on the day of activation; unused issued vouchers are listed separately. | Activation-day revenue and separate unactivated-voucher listing. |

## 4. Mandatory Edge Cases

| ID | Scenario from assignment | Expected behaviour |
|---|---|---|
| E1 | LOGIN exactly 24 hours after activation | Reject as EXPIRED. |
| E2 | Two devices on a 60-minute TIME voucher, both logged in for 30 minutes | Consume 60 device-minutes in total; shared balance reaches zero and both sessions end at the cut-off. |
| E3 | USAGE arrives after the device was idle-logged-out | Log the no-session error; do not deduct DATA. |
| E4 | LOGOUT for a device that never logged in | Produce an error line. |
| E5 | DATA balance is 0.4 MB and a 1 MB event arrives | Deduct only the remaining 0.4 MB; balance becomes zero and all sessions end at that event timestamp. |

Each edge case must have a named automated test and appear in the final test report.

## 5. Domain Model

Keep the model small and explicit:

- **VoucherType:** prefix, type (TIME/DATA), configured quantity, price and maximum concurrent devices.
- **Voucher:** unique code/ID, type reference, issued time, activation time, expiry time, original quantity, remaining quantity and activation-day metadata.
- **Session:** voucher ID, normalized MAC, login time, last USAGE/activity time, active/closed state and closure reason.
- **InputEvent:** timestamp, event type, voucher ID, MAC, optional MB amount and original input sequence.
- **LogEntry:** timestamp, event, voucher/MAC where relevant, outcome/reason code and resulting balance where required.
- **DailyReport:** voucher-level consumption/status, activation-day revenue and unused issued voucher list.

Use `datetime` for timestamps, `timedelta` for durations, and `Decimal` for MB and money. Do not use binary floating-point for quantities or currency.

## 6. Processing Design

### 6.1 High-level flow

1. Read voucher-type definitions and voucher issuance records.
2. Parse event rows into typed events while retaining each row's original sequence.
3. Sort valid real events by timestamp, preserving source order for equal timestamps.
4. Before each real event at time T, process all synthetic events due at or before T.
5. Process the real event, update state and append its log result.
6. After the final input event, process due events through the assignment's end-of-day boundary, close remaining sessions as required by the output contract, and produce the report.

Use a min-heap for generated events such as expiry, TIME cut-off and idle timeout. Real input events can remain in a stable sorted list. This avoids mixing two event sources in one complicated queue while preserving deterministic timestamp handling.

### 6.2 Equal timestamps and stale events

The design priority is:
1. EXPIRY
2. TIME/DATA CUT_OFF
3. IDLE_TIMEOUT
4. Real input events in original file order

A timeout scheduled for an earlier activity state must not close a session after a later USAGE event refreshed it. Store a session version/token with each scheduled timeout; process the timeout only if the token still matches and the session is still active. Apply the same versioning idea to rescheduled TIME cut-offs.

### 6.3 TIME accounting

Maintain one shared remaining TIME balance for the voucher. If k devices are active during an interval of t minutes, the interval consumes k × t device-minutes. When the active-session count changes, first settle consumption up to that timestamp, then calculate the next cut-off using the new active count.

Keep the internal balance exact at the supported timestamp precision. Round each completed session's reported/charged duration upward to whole minutes as BR-06 requires; do not repeatedly round intermediate intervals and deduct those rounded values from the shared balance. The aggregate shared consumption must never become negative or exceed the purchased quantity.

For E2, two devices active for 30 wall-clock minutes consume 60 device-minutes in total.

### 6.4 DATA accounting

For each valid USAGE event on a DATA voucher:
1. Parse the MB amount as Decimal.
2. Round that event upward to the next whole MB for charging.
3. Deduct no more than the remaining balance.
4. If the remaining balance becomes zero, close all sessions on that voucher at the event timestamp.

This handles E5: a 1 MB event against 0.4 MB remaining deducts 0.4 MB, not 1 MB, and never creates a negative balance.

### 6.5 Idle timeout

A successful LOGIN establishes the initial last-activity time. A valid USAGE event updates it. If no later USAGE arrives, the session closes at last activity + 10 minutes. For TIME vouchers, consumption stops at that automatic logout time.

A refreshed timeout invalidates the previous scheduled timeout using the session version/token. An event at the same timestamp as a due timeout is processed only after the timeout, according to the priority above.

## 7. Rejection and Validation

The assignment explicitly names `EXPIRED` and `DEVICE_LIMIT`. It also requires reason-coded rejection for login failures and an error line for LOGOUT without a session. E3 requires a no-session result for USAGE after idle logout.

Use stable internal reason identifiers and keep their printed formatting in the output adapter. The exact full rejection vocabulary, validation precedence, malformed-row behaviour and output punctuation must be aligned with the Week 2 visible expected outputs when supplied. Do not invent exact evaluator strings in advance.

Duplicate LOGIN for the same MAC on the same voucher while active is ignored, as BR-04 states; it is not treated as a second session.

## 8. Module Ownership

| Member | Owned work | Responsibilities |
|---|---|---|
| Member 1 — Devananda Ajith | `input_reader.py`, `reports.py`, `main.py`, parser/report tests | Read the official command-file format, validate/convert input rows, format session logs and daily reports, integrate CLI. |
| Member 2 — Sravan N | `models.py`, `engine.py`, `accounting.py`, core tests | Domain state, event processing, voucher/session lifecycle, TIME/DATA calculations, expiry, concurrency and idle timeout. |

Both members jointly review the shared model and every mandatory business rule. Each member must make genuine commits from their own GitHub account and must understand the full program for the individual viva.

## 9. Proposed Repository Layout

```text
EC-018-ECE-006/
├── README.md
├── requirements.txt
├── main.py
├── docs/
│   ├── design.md
│   ├── decision-log.md
│   └── design.pdf
├── src/
│   ├── __init__.py
│   ├── models.py
│   ├── input_reader.py
│   ├── engine.py
│   ├── accounting.py
│   └── reports.py
├── tests/
│   ├── test_input.py
│   ├── test_engine.py
│   ├── test_accounting.py
│   └── test_reports.py
└── sample_data/
    └── (organiser-provided sample files)
```

This deliberately avoids splitting a small command-line engine into many tiny modules. Add a module only if implementation demonstrates a real need.

## 10. Testing and Acceptance

- Use pytest and fixed timestamps; tests must not depend on the machine's current time.
- Unit-test TIME arithmetic, DATA rounding/capping, voucher activation, concurrency, duplicate LOGIN, expiry and idle timeout.
- Add explicit tests E1–E5.
- Test simultaneous synthetic events and equal-time real events.
- Test a USAGE event just before and exactly at an idle deadline.
- Test TIME cut-off recalculation when a device logs in or out.
- Compare the printed session log and voucher report byte-for-byte with organiser-provided visible expected outputs for the 40 visible vouchers.
- Keep the hidden 20-voucher set for final validation; do not hard-code sample-specific outcomes.

## 11. Input/Output Items Awaiting Week 2 Files

The email promises sample data and visible expected outputs during Week 2 but does not include:
- Input file names, file separation, headers or column order.
- Timestamp format/time zone and timestamp precision.
- Exact command representation for voucher types and voucher issuance.
- Whether the event file is guaranteed sorted.
- End-of-day boundary and treatment of sessions at that boundary.
- Exact log columns, report columns, error wording and decimal formatting.

Keep the parser and reporter isolated. Start the independent engine and accounting tests now; adapt only the input/output layer when the organiser files arrive.

## 12. Decisions and Risks

See `docs/decision-log.md` for the dated record. The main technical risk is reconciling exact shared TIME cut-off with per-session minute rounding. The implementation must not use rounded session charges to drive the shared real-time balance. The second risk is matching the organiser's exact output contract; the Week 2 sample and expected files are the source of truth for that layer.

## 13. Delivery Priorities

1. Implement and test the core models and accounting.
2. Implement event ordering, LOGIN/LOGOUT/USAGE and synthetic events.
3. Pass E1–E5 and all seven official business rules.
4. Integrate the official parser and exact output formatting.
5. Compare against visible expected outputs, fix defects, then consider stretch goals.
6. Complete README, PDF, decision log and five-minute demo.

**Submission deadline separately communicated by the organisers:** Saturday, 16 January 2027.
