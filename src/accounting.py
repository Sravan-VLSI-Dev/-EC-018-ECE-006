"""Exact voucher accounting helpers.

TIME is maintained as a shared balance in minutes, while elapsed usage is
accumulated as device-seconds. DATA is charged per event, rounded upward to
whole MB and capped at the remaining balance.
"""
from __future__ import annotations
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING
from .models import Voucher, VoucherKind, VoucherStatus

ZERO = Decimal("0")
SECONDS_PER_MINUTE = Decimal("60")

def settle_time(voucher: Voucher, at: datetime, active_devices: int) -> Decimal:
    """Settle shared TIME consumption through at; return consumed minutes.

    Call before changing the active-session count. Repeated calls at the same
    timestamp are safe. active_devices is the count during this interval.
    """
    if voucher.voucher_type.kind is not VoucherKind.TIME:
        raise ValueError("TIME accounting requires a TIME voucher")
    if active_devices < 0:
        raise ValueError("active_devices cannot be negative")
    previous = voucher.last_accounted_at
    if previous is None:
        voucher.last_accounted_at = at
        return ZERO
    if at < previous:
        raise ValueError("accounting timestamps must be non-decreasing")

    elapsed_seconds = Decimal(str((at - previous).total_seconds()))
    consumed_seconds = elapsed_seconds * active_devices
    available_seconds = voucher.remaining * SECONDS_PER_MINUTE
    actual_seconds = min(consumed_seconds, available_seconds)
    voucher.consumed_device_seconds += actual_seconds
    voucher.remaining = max(ZERO, voucher.remaining - actual_seconds / SECONDS_PER_MINUTE)
    voucher.last_accounted_at = at
    if voucher.remaining == ZERO:
        voucher.status = VoucherStatus.EXHAUSTED
    return actual_seconds / SECONDS_PER_MINUTE

def time_cutoff_at(voucher: Voucher, from_time: datetime, active_devices: int) -> datetime | None:
    """Return the exact next shared TIME exhaustion instant, if any."""
    if voucher.voucher_type.kind is not VoucherKind.TIME:
        raise ValueError("TIME cut-off requires a TIME voucher")
    if active_devices < 0:
        raise ValueError("active_devices cannot be negative")
    if active_devices == 0 or voucher.remaining <= ZERO:
        return None
    seconds = voucher.remaining * SECONDS_PER_MINUTE / active_devices
    microseconds = int((seconds * Decimal("1000000")).to_integral_value(rounding=ROUND_CEILING))
    return from_time + timedelta(microseconds=microseconds)

def rounded_data_charge(amount_mb: Decimal) -> Decimal:
    """Round one positive DATA usage event up to the next whole MB."""
    if amount_mb <= ZERO:
        raise ValueError("usage amount must be positive")
    return amount_mb.to_integral_value(rounding=ROUND_CEILING)

def deduct_data(voucher: Voucher, amount_mb: Decimal, at: datetime) -> Decimal:
    """Deduct a rounded USAGE event, capped at remaining DATA; return deduction."""
    if voucher.voucher_type.kind is not VoucherKind.DATA:
        raise ValueError("DATA accounting requires a DATA voucher")
    if amount_mb <= ZERO:
        raise ValueError("usage amount must be positive")
    if voucher.remaining <= ZERO:
        voucher.remaining = ZERO
        voucher.status = VoucherStatus.EXHAUSTED
        return ZERO
    charge = rounded_data_charge(amount_mb)
    deducted = min(charge, voucher.remaining)
    voucher.remaining -= deducted
    if voucher.remaining == ZERO:
        voucher.status = VoucherStatus.EXHAUSTED
    return deducted
