from datetime import datetime, timedelta
from decimal import Decimal
import pytest
from src.accounting import deduct_data, settle_time, time_cutoff_at
from src.models import Voucher, VoucherKind, VoucherStatus, VoucherType

def make_voucher(kind: VoucherKind, quantity: str, start: datetime) -> Voucher:
    plan = VoucherType("CAMP", kind, Decimal(quantity), Decimal("100"), 2)
    return Voucher("CAMP-001", plan, start)

def test_e2_two_devices_consume_shared_60_minute_balance_in_30_minutes():
    start = datetime(2027, 1, 1, 10, 0, 0)
    voucher = make_voucher(VoucherKind.TIME, "60", start)
    voucher.last_accounted_at = start
    cutoff = time_cutoff_at(voucher, start, active_devices=2)
    assert cutoff == start + timedelta(minutes=30)
    consumed = settle_time(voucher, cutoff, active_devices=2)
    assert consumed == Decimal("60")
    assert voucher.remaining == Decimal("0")
    assert voucher.status is VoucherStatus.EXHAUSTED
    assert voucher.consumed_device_seconds == Decimal("3600")

def test_time_settlement_uses_active_device_count_for_elapsed_interval():
    start = datetime(2027, 1, 1, 10, 0, 0)
    voucher = make_voucher(VoucherKind.TIME, "60", start)
    voucher.last_accounted_at = start
    settle_time(voucher, start + timedelta(minutes=10), active_devices=2)
    assert voucher.remaining == Decimal("40")
    cutoff = time_cutoff_at(voucher, start + timedelta(minutes=10), active_devices=1)
    assert cutoff == start + timedelta(minutes=50)

def test_e5_data_usage_is_capped_at_remaining_point_four_mb():
    at = datetime(2027, 1, 1, 10, 0, 0)
    voucher = make_voucher(VoucherKind.DATA, "0.4", at)
    deducted = deduct_data(voucher, Decimal("1"), at)
    assert deducted == Decimal("0.4")
    assert voucher.remaining == Decimal("0")
    assert voucher.status is VoucherStatus.EXHAUSTED

def test_data_event_rounds_up_to_next_whole_mb():
    at = datetime(2027, 1, 1, 10, 0, 0)
    voucher = make_voucher(VoucherKind.DATA, "5", at)
    deducted = deduct_data(voucher, Decimal("1.01"), at)
    assert deducted == Decimal("2")
    assert voucher.remaining == Decimal("3")

def test_time_accounting_rejects_time_travel():
    start = datetime(2027, 1, 1, 10, 0, 0)
    voucher = make_voucher(VoucherKind.TIME, "60", start)
    voucher.last_accounted_at = start
    with pytest.raises(ValueError, match="non-decreasing"):
        settle_time(voucher, start - timedelta(seconds=1), active_devices=1)
