**EC-018 · ECE-006**

Wi-Fi Hotspot Voucher and  
Session Accounting Engine

**WEEK 1 — DESIGN DOCUMENT**

| **Project field**          | **Details**                                            |
|----------------------------|--------------------------------------------------------|
| Team ID                    | EC-018                                                 |
| Project ID                 | ECE-006                                                |
| Repository (required name) | EC-018-ECE-006                                         |
| Implementation language    | Python 3.10+                                           |
| Test framework             | pytest                                                 |
| Date                       | 24 December 2026                                       |
| Member 1                   | Sravan N                                               |
| Member 2                   | Devananda Ajith                                        |
| Status                     | Design draft — pending team review and mentor approval |

Approval gate: No production application code is to be written until
this Week 1 design has been reviewed and approved by the mentor. The
command-file and expected-output specification for Week 2 must be used
when supplied; exact formats must not be guessed.

# 1. Purpose and Scope

This document explains how our team plans to build the Wi-Fi Hotspot
Voucher and Session Accounting Engine. It covers how vouchers and device
sessions will work, how events will be processed, which rules the system
must follow, how the work is divided, and how we plan to test the
finished program.

The project is a command-file-based program, not a website or mobile
app. It will read the supplied commands, manage prepaid Wi-Fi vouchers,
handle device LOGIN, LOGOUT and USAGE events, check voucher limits and
expiry, calculate TIME or DATA usage, and prepare session logs and daily
reports.

## 1.1 In scope

- Voucher issuance and registration with a unique voucher identifier,
  type, quantity and concurrency limit.

- Device session lifecycle, identified by voucher and MAC address.

- 24-hour validity window beginning at the first successful LOGIN.

- TIME voucher accounting across concurrent devices and DATA voucher
  accounting from USAGE events.

- Concurrency limits, duplicate LOGIN handling, idle timeout and
  synthetic event processing.

- Input validation, chronological event logs, revenue and unused-voucher
  reporting.

- Deterministic tests for all listed business rules and mandatory edge
  cases.

## 1.2 Out of scope

- Web interface, mobile application, GUI, deployment and visual styling.

- Network hardware integration or live packet capture; usage arrives as
  input events.

- Features not stated in the project brief unless approved as a stretch
  goal.

- Assuming a final command-file syntax or output layout before the Week
  2 specification is provided.

# 2. Glossary

| **Term**                | **Meaning**                                                                                               |
|-------------------------|-----------------------------------------------------------------------------------------------------------|
| Voucher                 | A prepaid entitlement for hotspot access, identified by a unique voucher ID.                              |
| TIME voucher            | A voucher whose quantity is measured in minutes; consumption accrues while each device session is active. |
| DATA voucher            | A voucher whose quantity is measured in MB; consumption is deducted from USAGE events.                    |
| Issued voucher          | A created voucher that has not yet had a successful LOGIN.                                                |
| Activation              | The instant of the first successful LOGIN; it starts the 24-hour validity window.                         |
| Validity window         | The interval from activation up to, but not including, activation + 24 hours.                             |
| Device                  | A client identified by its MAC address.                                                                   |
| Session                 | A device's active connection to a voucher, from successful LOGIN until LOGOUT or automatic termination.   |
| Concurrent-device limit | Maximum number of simultaneously active device sessions permitted by a voucher.                           |
| Last activity           | Timestamp of the latest successful LOGIN or valid USAGE event for a session.                              |
| Idle timeout            | Automatic session termination at last activity + 10 minutes if no qualifying activity occurs.             |
| Synthetic event         | An engine-generated event such as expiry, cutoff or idle timeout, inserted into the event timeline.       |
| TIME balance            | Remaining minutes on a TIME voucher, tracked with exact elapsed time internally.                          |
| DATA balance            | Remaining MB on a DATA voucher, tracked without allowing a negative balance.                              |
| Session log             | Chronological record of accepted, rejected and synthetic session events.                                  |
| Activation day          | Calendar day on which the voucher's first successful LOGIN occurs; revenue is attributed to this day.     |
| End-of-day closure      | Automatic termination of any still-open sessions at the configured end-of-day instant.                    |

# 3. Domain Model and Architecture

We will keep the program in separate modules so each part has a clear
job. The main engine will handle the event flow and voucher logic, while
separate modules will read the input and prepare the reports. We are
keeping the parser and reporter independent because the final command
and output formats have not been provided yet.

> +-----------------------+  
> \| main.py \|  
> \| orchestration / CLI \|  
> +-----------+-----------+  
> \|  
> +---------------+----------------+  
> \| \|  
> +-------v--------+ +-------v--------+  
> \| parser.py \| \| reporter.py \|  
> \| parse commands \| \| logs / reports \|  
> \| validate rows \| +-------^--------+  
> +-------+--------+ \|  
> \| \|  
> +-------v--------------------------------+------+  
> \| engine.py \|  
> \| priority timeline + event dispatch + EOD \|  
> +-------+------------------+--------------------+  
> \| \|  
> +-------v------+ +------v--------+  
> \| timeline.py \| \| session.py \|  
> \| event queue \| \| device state \|  
> +--------------+ +---------------+  
> \| \|  
> +-----v------+ +-----v------+  
> \| voucher.py \| \| billing.py \|  
> \| lifecycle \| \| TIME / DATA\|  
> +------------+ +------------+  
> \|  
> +-----v------+  
> \| models.py \|  
> \| shared DTOs\|  
> +------------+

## 3.1 Main domain objects

| **Object**      | **Key data / responsibility**                                                                                                                                      |
|-----------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Voucher         | voucher_id, voucher_type (TIME/DATA), total_quantity, remaining_quantity, max_devices, issued_at, activated_at, expires_at, state, activation_day, cutoff_version. |
| Session         | voucher_id, mac_address, login_at, last_activity_at, session_state, version, accumulated exact duration / usage metadata.                                          |
| Event           | timestamp, event_type, source_sequence, voucher_id, MAC and event-specific payload.                                                                                |
| ScheduledEvent  | timestamp, priority, sequence, event_type, target identifiers and version token.                                                                                   |
| SessionLogEntry | timestamp, event type, voucher/MAC, result, reason code and relevant balance.                                                                                      |
| DailyReport     | report date, voucher summaries, revenue total and unused issued vouchers.                                                                                          |

## 3.2 Voucher lifecycle

> ISSUED -- first successful LOGIN --\> ACTIVE  
> ACTIVE -- 24-hour validity boundary --\> EXPIRED  
> ACTIVE -- TIME/DATA balance reaches zero --\> EXHAUSTED  
> ISSUED -- no successful LOGIN by end of reporting horizon --\> remains
> ISSUED

A rejected LOGIN does not activate a voucher. A successful first LOGIN
sets activation_at and expires_at = activation_at + 24 hours. A voucher
cannot be used at or after expires_at.

## 3.3 Session lifecycle

> NO SESSION -- valid LOGIN --\> ACTIVE SESSION  
> ACTIVE SESSION -- LOGOUT --\> CLOSED  
> ACTIVE SESSION -- IDLE_TIMEOUT --\> CLOSED  
> ACTIVE SESSION -- voucher expiry / balance cutoff --\> CLOSED  
> ACTIVE SESSION -- END_OF_DAY --\> CLOSED

# 4. Event Ordering and Processing Model

The engine will use one priority queue for both commands from the input
file and events generated automatically by the system. Events will be
ordered by timestamp, priority and sequence number. This gives the same
result every time when two or more events have the same timestamp.

| **Priority** | **Event class**  | **Meaning**                                                   |
|--------------|------------------|---------------------------------------------------------------|
| 0            | EXPIRY           | Voucher validity boundary.                                    |
| 1            | CUT_OFF          | TIME or DATA balance reaches zero.                            |
| 2            | IDLE_TIMEOUT     | Session reaches its inactivity deadline.                      |
| 3            | Real input event | LOGIN, LOGOUT or USAGE; stable source-file order breaks ties. |

## 4.1 Processing algorithm

1.  Parse the input file into typed events. Reject malformed rows
    individually with the specified error result; continue processing
    subsequent valid rows.

2.  Preserve original sequence numbers. If rows are out of timestamp
    order, stable-sort them and emit the required warning.

3.  Before processing each real event at timestamp T, fire every
    synthetic event due at or before T. Continue firing newly scheduled
    synthetic events that are also due by T.

4.  Dispatch the real event after all higher-priority synthetic events
    at that timestamp have been handled.

5.  On successful LOGIN or qualifying USAGE, update last activity,
    increment the session version and schedule a new idle timeout at
    last_activity + 10 minutes. Old timeout events become stale and are
    ignored.

6.  For TIME vouchers, when k devices are active, schedule a cutoff
    based on remaining exact time divided by k. Whenever k changes,
    invalidate the old cutoff version and reschedule.

7.  On first successful LOGIN, schedule voucher expiry at activation +
    24 hours.

8.  At end of input, process synthetic events through the configured
    end-of-day instant, then close remaining sessions with END_OF_DAY
    and generate reports.

## 4.2 TIME accounting

TIME consumption is the sum of elapsed session time across all active
devices. With k active devices, one wall-clock minute consumes k
device-minutes from the shared balance. The engine tracks elapsed time
exactly (seconds or an equivalent exact duration), computes the true
cutoff instant, and rounds each completed session's charge upward to
whole minutes. The aggregate charge must never exceed the voucher's
purchased quantity.

## 4.3 DATA accounting

DATA is deducted only when a valid USAGE event is processed. Each usage
event is rounded up to the next MB according to the agreed rule, then
capped at the remaining balance. If the balance reaches zero, all
sessions on that voucher terminate at that event timestamp. No balance
may become negative.

## 4.4 Idle-timeout versioning

A session's version token is incremented whenever activity resets its
idle deadline. A queued timeout is effective only if its version token
still matches the current session version and the session remains
active. This avoids deleting arbitrary entries from the priority queue.

# 5. Business Rule Register

| **ID** | **Rule**                                                                                                                                             | **Planned test**                  |
|--------|------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------|
| BR-01  | A voucher's 24-hour validity window starts at its first successful LOGIN; LOGIN at or after activation + 24 hours is rejected as EXPIRED.            | test_BR_01_validity_window        |
| BR-02  | TIME consumption accrues from LOGIN to LOGOUT for each device; device durations are summed against one shared voucher balance.                       | test_BR_02_time_accounting        |
| BR-03  | DATA voucher balance is deducted from USAGE events; when it reaches zero, all sessions end at that event timestamp.                                  | test_BR_03_data_accounting        |
| BR-04  | A voucher permits no more than its configured maximum number of concurrent device sessions.                                                          | test_BR_04_concurrency_limit      |
| BR-05  | A session with no USAGE for 10 minutes is automatically logged out at last activity + 10 minutes.                                                    | test_BR_05_idle_timeout           |
| BR-06  | TIME is rounded up to whole minutes per completed session; DATA is rounded up to the next MB per usage event.                                        | test_BR_06_rounding               |
| BR-07  | Revenue is counted on the voucher activation day; issued but never activated vouchers are listed separately.                                         | test_BR_07_revenue_and_unused     |
| BR-08  | A duplicate LOGIN for the same MAC on the same voucher while that session is active is ignored.                                                      | test_BR_08_duplicate_login        |
| BR-09  | LOGOUT without an active matching session produces LOGOUT_NO_SESSION.                                                                                | test_BR_09_logout_no_session      |
| BR-10  | USAGE without an active matching session produces USAGE_NO_SESSION.                                                                                  | test_BR_10_usage_no_session       |
| BR-11  | A successful LOGIN and a valid USAGE event update the session's last-activity timestamp and reset its idle deadline.                                 | test_BR_11_activity_resets_idle   |
| BR-12  | Before each real event at T, process all synthetic events due at or before T, including newly scheduled due events.                                  | test_BR_12_synthetic_before_real  |
| BR-13  | Equal-time event priority is EXPIRY, CUT_OFF, IDLE_TIMEOUT, then real input events in stable file order.                                             | test_BR_13_event_tie_order        |
| BR-14  | Only the first successful LOGIN activates a voucher and starts its validity window.                                                                  | test_BR_14_first_login_activates  |
| BR-15  | Voucher expiry terminates all open sessions at the expiry timestamp.                                                                                 | test_BR_15_expiry_closes_sessions |
| BR-16  | A LOGIN against a voucher with zero remaining balance is rejected as EXHAUSTED.                                                                      | test_BR_16_zero_balance_login     |
| BR-17  | For a TIME voucher with k active devices, the cutoff is rescheduled whenever k changes; each active device consumes the shared balance concurrently. | test_BR_17_reschedule_time_cutoff |
| BR-18  | TIME session charges are finalized at session end, rounded up per session and capped so aggregate charges do not exceed the voucher quantity.        | test_BR_18_capped_time_charge     |
| BR-19  | USAGE on a TIME voucher does not deduct DATA; it only refreshes the session's activity deadline when valid.                                          | test_BR_19_time_usage_activity    |
| BR-20  | An idle timeout on a DATA voucher closes only the idle device session and does not deduct DATA balance.                                              | test_BR_20_data_idle_scope        |
| BR-21  | An event referencing an unknown voucher is rejected with UNKNOWN_VOUCHER.                                                                            | test_BR_21_unknown_voucher        |
| BR-22  | Invalid MAC, invalid MB value, invalid timestamp or malformed input line produces INVALID_INPUT; skip the bad row and continue.                      | test_BR_22_invalid_input          |
| BR-23  | Out-of-order input rows are stable-sorted by timestamp and a warning is emitted.                                                                     | test_BR_23_stable_sort_warning    |
| BR-24  | The session log contains accepted, rejected and synthetic events in chronological order.                                                             | test_BR_24_chronological_log      |
| BR-25  | The end-of-day report includes per-voucher details, daily revenue and a separate list of unused issued vouchers.                                     | test_BR_25_daily_report           |
| BR-26  | LOGIN validation follows one fixed validation order so that a given input produces a deterministic rejection reason.                                 | test_BR_26_login_validation_order |
| BR-27  | At end of day, process due synthetic events and close every remaining active session with END_OF_DAY.                                                | test_BR_27_end_of_day_closure     |

# 6. Mandatory Edge Cases

| **Case** | **Input condition**                                                       | **Expected result**                                                                                         |
|----------|---------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| E1       | LOGIN exactly 24 hours after activation                                   | Reject as EXPIRED; no session is created.                                                                   |
| E2       | Two devices use a 60-minute TIME voucher concurrently for 30 minutes each | Shared balance is exhausted at 10:30; both sessions terminate at 10:30.                                     |
| E3       | USAGE arrives after the session has been idle-logged-out                  | Emit USAGE_NO_SESSION; do not deduct usage.                                                                 |
| E4       | LOGOUT arrives when no matching session exists                            | Emit LOGOUT_NO_SESSION.                                                                                     |
| E5       | DATA balance is 0.4 MB and a 1 MB USAGE event arrives                     | Charge only the remaining 0.4 MB; balance becomes zero and all voucher sessions end at the event timestamp. |

These cases are mandatory acceptance tests and must be represented
directly in the automated test suite.

# 7. Module Ownership

Our team has two members. The work is divided by module, with the more
complex event-processing and billing work assigned to Member 1 and the
supporting input and reporting work assigned to Member 2. We will agree
on shared data structures before coding. Both members will use their own
GitHub accounts and contribute through branches and pull requests.

| **Member**                 | **Responsibility**                      | **Owned files**                                                                | **Primary rules**                      | **Test files**                              |
|----------------------------|-----------------------------------------|--------------------------------------------------------------------------------|----------------------------------------|---------------------------------------------|
| Sravan N (Member 1)        | Core timeline and session engine        | src/timeline.py; src/session.py; src/engine.py; src/voucher.py; src/billing.py | BR-01–BR-06; BR-08–BR-20; BR-26; BR-27 | tests/test_engine.py; tests/test_voucher.py |
| Devananda Ajith (Member 2) | Supporting input, validation and output | src/parser.py; src/validator.py; src/reporter.py; src/registry.py; main.py     | BR-07; BR-21–BR-25                     | tests/test_input.py; tests/test_report.py   |

## 7.1 Shared responsibilities

- src/models.py is jointly designed, reviewed and frozen before Week 2
  implementation; changes require both members' agreement.

- Member 1 reviews Member 2's parser, validator, registry, reporter and
  integration changes; Member 2 reviews Member 1's engine and billing
  changes.

- Both of us will take part in integration testing and review all the
  business rules. We will also make sure that each member understands
  the complete project and can explain it during the viva.

- README, decision log and usage documentation are maintained
  collaboratively; Member 2 coordinates documentation and reporting,
  while Member 1 supplies core-engine design details.

- Both members make meaningful commits through their own accounts.
  Commit messages include the relevant BR identifier.

## 7.2 Git workflow

- Do not commit directly to main; create a focused feature branch for
  each change.

- Open a pull request targeting main and obtain at least one approval
  before merging.

- Use descriptive commit messages, for example: \`BR-05 add idle timeout
  scheduling\`.

- Keep changes scoped to owned modules; discuss shared-interface changes
  before editing models.py.

- Keep the team roster consistent across the README and project documents: Sravan N and Devananda Ajith.

# 8. Shared Interface Contract (models.py)

The following is our proposed shared interface for the main data
structures. We will review it together and finalise it before starting
implementation.

> from dataclasses import dataclass, field  
> from datetime import datetime  
> from decimal import Decimal  
> from enum import Enum  
>   
> class VoucherType(Enum):  
> TIME = "TIME"  
> DATA = "DATA"  
>   
> class VoucherState(Enum):  
> ISSUED = "ISSUED"  
> ACTIVE = "ACTIVE"  
> EXPIRED = "EXPIRED"  
> EXHAUSTED = "EXHAUSTED"  
>   
> class SessionState(Enum):  
> ACTIVE = "ACTIVE"  
> CLOSED = "CLOSED"  
>   
> @dataclass  
> class Voucher:  
> voucher_id: str  
> voucher_type: VoucherType  
> total_quantity: Decimal  
> remaining_quantity: Decimal  
> max_devices: int  
> issued_at: datetime  
> state: VoucherState = VoucherState.ISSUED  
> activated_at: datetime \| None = None  
> expires_at: datetime \| None = None  
> activation_day: str \| None = None  
> cutoff_version: int = 0  
>   
> @dataclass  
> class Session:  
> voucher_id: str  
> mac_address: str  
> login_at: datetime  
> last_activity_at: datetime  
> state: SessionState = SessionState.ACTIVE  
> version: int = 0  
>   
> @dataclass  
> class Event:  
> timestamp: datetime  
> event_type: str  
> sequence: int  
> voucher_id: str  
> mac_address: str \| None = None  
> amount_mb: Decimal \| None = None

All quantities and monetary values requiring decimal precision use
decimal.Decimal; binary floating-point must not be used for billing or
usage quantities. TIME duration is tracked with exact time units
internally. The final interface may be adjusted when the official Week 2
command-file specification is received.

# 9. LOGIN Validation Order

BR-26 requires a fixed validation order. The proposed order below should
be agreed by the team and checked against the official specification
before implementation. The first failing condition determines the
rejection reason.

9.  Voucher identifier exists; otherwise UNKNOWN_VOUCHER.

10. Input fields and MAC address are valid; otherwise INVALID_INPUT.

11. Voucher is not expired; otherwise EXPIRED.

12. Voucher is not exhausted and has positive remaining balance;
    otherwise EXHAUSTED.

13. The same MAC does not already have an active session on this
    voucher; duplicate LOGIN is ignored per BR-08.

14. The voucher has an available concurrent-device slot; otherwise
    reject using the agreed capacity error code.

15. If all checks pass, create the session; if this is the first
    successful LOGIN, activate the voucher and schedule expiry.

The exact rejection code for concurrency-limit failure and the exact
duplicate-LOGIN log wording must be confirmed against the Week 2
specification; do not invent output strings.

# 10. Test Strategy and Traceability

- We will use pytest and fixed timestamps so that tests give predictable
  results. Tests should not depend on the computer's current time.

- Create focused unit tests for voucher lifecycle, session lifecycle,
  billing arithmetic, event priority and idle-timeout invalidation.

- Create integration tests that feed ordered and out-of-order command
  streams through the engine and compare exact logs/reports once
  official formats arrive.

- Test all 27 BR entries and mandatory edge cases E1–E5. Each test name
  in the register maps to a rule.

- Include boundary tests at activation + 24h, idle deadline, exact zero
  balance, simultaneous synthetic events, and TIME cutoff rescheduling
  when active-device count changes.

- Use Decimal values for DATA and exact duration values for TIME; assert
  balances never become negative and charged quantities never exceed
  voucher quantity.

# 11. Open Clarifications for Organisers

| **ID** | **Clarification**                                                                                                                                        |
|--------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| Q1     | Confirm the 24-hour boundary: should LOGIN at exactly activation + 24 hours be rejected as EXPIRED? Proposed interpretation: yes.                        |
| Q2     | Confirm exact TIME cutoff and rounding semantics, especially fractional minutes and per-session round-up while enforcing a shared cap.                   |
| Q3     | Confirm handling of out-of-order command rows. Proposed interpretation: stable-sort by timestamp and emit a warning.                                     |
| Q4     | Confirm the end-of-day instant and whether open sessions close at that instant with END_OF_DAY.                                                          |
| Q5     | Confirm exact error codes and output lines for LOGOUT_NO_SESSION and USAGE_NO_SESSION.                                                                   |
| Q6     | Confirm whether the same MAC may be active under different voucher IDs simultaneously. Proposed interpretation: allowed unless the brief says otherwise. |
| Q7     | Provide the exact Week 2 command-file syntax and expected-output format, including field order, timestamps, decimal precision and log wording.           |

We still need answers to these questions from the organisers. We have
not sent them yet, so the suggested answers in this document should be
treated as assumptions until they are confirmed. We should send the
questions in the existing project email thread.

# 12. Risks, Assumptions and Decisions

| **Topic**               | **Current position**                                                                                                                       |
|-------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| Command/output contract | Not yet available in the handoff; parser and reporter must remain isolated until the official specification arrives.                       |
| Event ordering          | Use a priority queue ordered by timestamp, priority and sequence; synthetic events due at or before a real event fire first.               |
| Stale synthetic events  | Use session/cutoff version tokens; ignore obsolete queued events.                                                                          |
| TIME accounting         | Track exact elapsed duration and aggregate device consumption; round completed session charges upward and cap total at purchased quantity. |
| DATA accounting         | Round each usage event upward to MB, capped at remaining DATA balance.                                                                     |
| Voucher revenue         | Attribute revenue to first successful activation day; report unactivated issued vouchers separately.                                       |
| Team size               | Team EC-018 has two active members: Sravan N and Devananda Ajith.                                    |
| Repository name         | Required canonical name is EC-018-ECE-006; the current GitHub repository name still includes a leading hyphen and must be renamed manually.                           |

# 13. Out of Scope and Stretch Goals

The team will prioritise correct implementation of the required voucher,
session, billing, validation and reporting rules. No stretch feature
will be started until the core rules and mandatory edge cases pass.

- Potential stretch work may be considered only after the core
  requirements are complete and tested.

- Any skipped stretch goal or deviation from an assumption must be
  recorded in the decision log and README.

- No UI, framework, deployment or visual-polish work is planned for this
  command-file engine.

# 14. Week 1 Review and Sign-off

**☐** Both members have reviewed the glossary and domain model.

**☐** Both members agree on the event priority queue and synthetic-event
processing model.

**☐** Both members have reviewed the complete BR-01 to BR-27 register
and E1–E5.

**☐** Module ownership and test ownership are agreed.

**☐** Shared models.py interface is reviewed and frozen for Week 2.

**☐** Open questions Q1–Q7 are reviewed and sent to organisers.

**☐** README documents the two-member team and repository naming issue.

**☐** Design document is submitted to mentor and approval is received
before production code begins.

| **Member** | **Name**        | **Signature / confirmation** | **Date** |
|------------|-----------------|------------------------------|----------|
| Member 1   | Sravan N        |                              |          |
| Member 2   | Devananda Ajith |                              |          |
| Mentor     |                 |                              |          |

Document status: Draft. Both team members still need to review it, the
open questions need to be sent to the organisers, and the mentor must
approve the design before implementation begins.

# Appendix A — Repository Layout (planned)

> EC-018-ECE-006/  
> ├── README.md  
> ├── docs/  
> │ ├── design.md  
> │ ├── decision-log.md  
> │ └── Week_1_Design_Document.docx  
> ├── src/  
> │ ├── models.py  
> │ ├── timeline.py  
> │ ├── session.py  
> │ ├── engine.py  
> │ ├── voucher.py  
> │ ├── billing.py  
> │ ├── parser.py  
> │ ├── validator.py  
> │ ├── reporter.py  
> │ └── registry.py  
> ├── tests/  
> │ ├── test_engine.py  
> │ ├── test_voucher.py  
> │ ├── test_input.py  
> │ └── test_report.py  
> ├── main.py  
> └── requirements.txt

This is a planned layout only. Files containing production application
logic are not to be created until mentor approval.


## Submission schedule

The final submission deadline announced by 10 SECONDS is Saturday, 16 January 2027. The repository must contain the README, design document (PDF), test suite, decision log and a link to a five-minute demo video.