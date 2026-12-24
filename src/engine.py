"""Timestamp-ordered event engine for voucher sessions.

Real events are stable-sorted by timestamp and input order. Synthetic events
(expiry, shared TIME exhaustion, idle timeout) are processed before a real
event at the same timestamp. Synthetic priority is expiry, TIME cut-off,
then idle timeout.
"""
from __future__ import annotations
import heapq
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING
from enum import Enum
from itertools import count
from typing import Iterable
from .accounting import deduct_data, settle_time, time_cutoff_at
from .models import Session, SessionStatus, Voucher, VoucherKind, VoucherStatus

IDLE_LIMIT = timedelta(minutes=10)
VALIDITY = timedelta(hours=24)

class EventType(str, Enum):
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    USAGE = "USAGE"

@dataclass(frozen=True)
class Event:
    voucher_id: str
    event_type: EventType
    mac_address: str
    timestamp: datetime
    amount_mb: Decimal = Decimal("0")
    sequence: int = 0

@dataclass(frozen=True)
class LogEntry:
    timestamp: datetime
    event: str
    voucher_id: str
    mac_address: str = "-"
    reason: str = ""
    amount: Decimal | None = None

class VoucherEngine:
    """In-memory deterministic state machine; parsing and formatting stay outside."""
    def __init__(self, vouchers: Iterable[Voucher]):
        voucher_list = list(vouchers)
        self.vouchers = {v.voucher_id: v for v in voucher_list}
        if len(self.vouchers) != len(voucher_list):
            raise ValueError("duplicate voucher IDs")
        self.sessions: dict[tuple[str, str], Session] = {}
        self.logs: list[LogEntry] = []
        self._queue: list[tuple[datetime, int, int, str, str, str, int]] = []
        self._serial = count()
        self._cutoff_generation: dict[str, int] = {}

    def process(self, events: Iterable[Event]) -> list[LogEntry]:
        ordered = sorted(events, key=lambda e: (e.timestamp, e.sequence))
        previous: datetime | None = None
        for event in ordered:
            if previous is not None and event.timestamp < previous:
                raise ValueError("events must be timestamp ordered")
            self._run_due(event.timestamp)
            self._handle_real(event)
            previous = event.timestamp
        return self.logs

    def finish(self, until: datetime) -> list[LogEntry]:
        """Process scheduled events through an explicit reporting boundary.

        Call with the end-of-day timestamp after the final input event so idle
        timeouts and expiries that occur after the last row are not omitted.
        """
        self._run_due(until)
        return self.logs

    def _schedule(self, at: datetime, priority: int, kind: str, voucher_id: str, mac: str = "", version: int = 0) -> None:
        heapq.heappush(self._queue, (at, priority, next(self._serial), kind, voucher_id, mac, version))

    def _active(self, voucher_id: str) -> list[Session]:
        return [s for (vid, _), s in self.sessions.items() if vid == voucher_id and s.status is SessionStatus.ACTIVE]

    def _schedule_cutoff(self, voucher: Voucher, at: datetime) -> None:
        if voucher.voucher_type.kind is not VoucherKind.TIME: return
        generation = self._cutoff_generation.get(voucher.voucher_id, 0) + 1
        self._cutoff_generation[voucher.voucher_id] = generation
        cutoff = time_cutoff_at(voucher, at, len(self._active(voucher.voucher_id)))
        if cutoff is not None:
            self._schedule(cutoff, 1, "TIME_CUTOFF", voucher.voucher_id, version=generation)

    def _settle_before_session_change(self, voucher: Voucher, at: datetime) -> None:
        if voucher.voucher_type.kind is VoucherKind.TIME:
            settle_time(voucher, at, len(self._active(voucher.voucher_id)))

    def _close_session(self, session: Session, at: datetime, reason: str) -> None:
        if session.status is SessionStatus.CLOSED: return
        voucher = self.vouchers[session.voucher_id]
        self._settle_before_session_change(voucher, at)
        if voucher.voucher_type.kind is VoucherKind.TIME:
            seconds = Decimal(str((at - session.login_at).total_seconds()))
            session.charged_minutes = int((seconds / Decimal("60")).to_integral_value(rounding=ROUND_CEILING))
        session.close(at, reason)
        self.logs.append(LogEntry(at, "LOGOUT", session.voucher_id, session.mac_address, reason))
        if voucher.voucher_type.kind is VoucherKind.TIME:
            self._schedule_cutoff(voucher, at)

    def _close_all(self, voucher: Voucher, at: datetime, reason: str) -> None:
        active = self._active(voucher.voucher_id)
        if voucher.voucher_type.kind is VoucherKind.TIME and active:
            self._settle_before_session_change(voucher, at)
        for session in active:
            if voucher.voucher_type.kind is VoucherKind.TIME:
                seconds = Decimal(str((at - session.login_at).total_seconds()))
                session.charged_minutes = int((seconds / Decimal("60")).to_integral_value(rounding=ROUND_CEILING))
            session.close(at, reason)
            self.logs.append(LogEntry(at, "LOGOUT", voucher.voucher_id, session.mac_address, reason))
        self._schedule_cutoff(voucher, at)

    def _run_due(self, until: datetime) -> None:
        while self._queue and self._queue[0][0] <= until:
            at, priority, _, kind, voucher_id, mac, version = heapq.heappop(self._queue)
            voucher = self.vouchers[voucher_id]
            if kind == "EXPIRE":
                if voucher.status in (VoucherStatus.ACTIVE, VoucherStatus.ISSUED) and voucher.expires_at == at:
                    self._close_all(voucher, at, "EXPIRED")
                    voucher.status = VoucherStatus.EXPIRED
                    self.logs.append(LogEntry(at, "EXPIRED", voucher_id, reason="VALIDITY_WINDOW_ENDED"))
            elif kind == "TIME_CUTOFF":
                if self._cutoff_generation.get(voucher_id) != version or voucher.status is not VoucherStatus.ACTIVE:
                    continue
                self._settle_before_session_change(voucher, at)
                if voucher.remaining == 0:
                    self._close_all(voucher, at, "TIME_BALANCE_EXHAUSTED")
                    self.logs.append(LogEntry(at, "CUT_OFF", voucher_id, reason="TIME_BALANCE_EXHAUSTED"))
            elif kind == "IDLE":
                session = self.sessions.get((voucher_id, mac))
                if session and session.status is SessionStatus.ACTIVE and session.version == version and session.last_activity_at + IDLE_LIMIT == at:
                    self._close_session(session, at, "IDLE_TIMEOUT")

    def _handle_real(self, event: Event) -> None:
        voucher = self.vouchers.get(event.voucher_id)
        if voucher is None:
            self.logs.append(LogEntry(event.timestamp, event.event_type.value, event.voucher_id, event.mac_address, "UNKNOWN_VOUCHER")); return
        key = (event.voucher_id, event.mac_address)
        session = self.sessions.get(key)
        at = event.timestamp
        if event.event_type is EventType.LOGIN:
            if session and session.status is SessionStatus.ACTIVE:
                self.logs.append(LogEntry(at, "LOGIN_IGNORED", event.voucher_id, event.mac_address, "ALREADY_ACTIVE")); return
            if voucher.status is VoucherStatus.ISSUED:
                voucher.activated_at = at
                voucher.expires_at = at + VALIDITY
                voucher.status = VoucherStatus.ACTIVE
                voucher.last_accounted_at = at if voucher.voucher_type.kind is VoucherKind.TIME else None
                self._schedule(voucher.expires_at, 0, "EXPIRE", voucher.voucher_id)
            if voucher.status is VoucherStatus.EXPIRED or (voucher.expires_at and at >= voucher.expires_at):
                voucher.status = VoucherStatus.EXPIRED
                self.logs.append(LogEntry(at, "LOGIN_REJECTED", event.voucher_id, event.mac_address, "EXPIRED")); return
            if voucher.status is VoucherStatus.EXHAUSTED or voucher.remaining <= 0:
                self.logs.append(LogEntry(at, "LOGIN_REJECTED", event.voucher_id, event.mac_address, "NO_BALANCE")); return
            if len(self._active(event.voucher_id)) >= voucher.voucher_type.max_devices:
                self.logs.append(LogEntry(at, "LOGIN_REJECTED", event.voucher_id, event.mac_address, "DEVICE_LIMIT")); return
            # Settle using the pre-login active-device count; inactive gaps are free.
            self._settle_before_session_change(voucher, at)
            new_session = Session(event.voucher_id, event.mac_address, at, at)
            self.sessions[key] = new_session
            self.logs.append(LogEntry(at, "LOGIN", event.voucher_id, event.mac_address, "ACCEPTED"))
            self._schedule(at + IDLE_LIMIT, 2, "IDLE", event.voucher_id, event.mac_address, new_session.version)
            if voucher.voucher_type.kind is VoucherKind.TIME:
                self._schedule_cutoff(voucher, at)
        elif event.event_type is EventType.LOGOUT:
            if not session or session.status is SessionStatus.CLOSED:
                self.logs.append(LogEntry(at, "LOGOUT_ERROR", event.voucher_id, event.mac_address, "NO_ACTIVE_SESSION")); return
            self._close_session(session, at, "USER_LOGOUT")
        elif event.event_type is EventType.USAGE:
            if not session or session.status is SessionStatus.CLOSED:
                self.logs.append(LogEntry(at, "USAGE_ERROR", event.voucher_id, event.mac_address, "NO_ACTIVE_SESSION")); return
            if voucher.voucher_type.kind is VoucherKind.DATA:
                deducted = deduct_data(voucher, event.amount_mb, at)
                session.last_activity_at = at
                session.version += 1
                self.logs.append(LogEntry(at, "USAGE", event.voucher_id, event.mac_address, "ACCEPTED", deducted))
                if voucher.remaining == 0:
                    self._close_all(voucher, at, "DATA_BALANCE_EXHAUSTED")
                    self.logs.append(LogEntry(at, "CUT_OFF", voucher_id=event.voucher_id, reason="DATA_BALANCE_EXHAUSTED"))
                else:
                    self._schedule(at + IDLE_LIMIT, 2, "IDLE", event.voucher_id, event.mac_address, session.version)
            else:
                # TIME usage packets refresh inactivity but do not consume TIME.
                session.last_activity_at = at
                session.version += 1
                self.logs.append(LogEntry(at, "USAGE", event.voucher_id, event.mac_address, "ACTIVITY"))
                self._schedule(at + IDLE_LIMIT, 2, "IDLE", event.voucher_id, event.mac_address, session.version)
