# EC-018 · ECE-006 — Wi-Fi Hotspot Voucher and Session Accounting Engine

A Python 3.10+ command-file-driven engine for prepaid Wi-Fi hotspot vouchers, device sessions, TIME/DATA accounting, idle timeouts and end-of-day reports.

## Team

| Member | Responsibility |
|---|---|
| Sravan N (Member 1) | Core timeline, sessions, voucher lifecycle, billing and engine |
| Devananda Ajith (Member 2) | Input parsing, validation, registry, reporting and integration |

**Team EC-018 has exactly two active members.**

## Technology

- Python 3.10+
- pytest
- `decimal.Decimal` for decimal-sensitive usage and accounting
- Deterministic priority-queue event processing

## Current project status

- [x] Initial README committed
- [x] Week 1 design prepared
- [ ] Team review and mentor approval of the design
- [ ] Official Week 2 command-file and expected-output specification received
- [ ] Core implementation and tests
- [ ] Full rule/edge-case verification
- [ ] Final documentation and five-minute demo

**Approval gate:** Production application code must not begin until the mentor approves the Week 1 design. Do not guess the official command-file syntax, error strings or output layout.

## Project documents

- [Week 1 design document](docs/design.md)
- [Decision log](docs/decision-log.md)

## Final submission

**Deadline: Saturday, 16 January 2027.**

The final repository submission must include:
1. README
2. Design document in PDF format
3. Automated test suite
4. Decision log
5. Link to a five-minute demo video

The team must also reply on its existing assignment email thread with the repository link and subject: **EC-018 – Final Submission**.

## Git workflow

- Work on focused feature branches; avoid direct commits to `main`.
- Open pull requests and request review from the other team member.
- Include the relevant business-rule ID in commit messages where applicable.
- Both members must contribute from their own GitHub accounts and understand the full system for the individual viva.

## Repository naming

The required repository name is `EC-018-ECE-006`. The current GitHub repository name is still `-EC-018-ECE-006`; it must be renamed manually in GitHub Settings → General → Repository name.
