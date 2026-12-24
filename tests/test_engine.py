from datetime import datetime, timedelta
from decimal import Decimal
from src.engine import Event, EventType, VoucherEngine
from src.models import Voucher, VoucherKind, VoucherStatus, VoucherType

BASE = datetime(2027, 1, 1, 10, 0, 0)
def make_voucher(kind=VoucherKind.TIME, qty="60", max_devices=2):
    return Voucher("V-1", VoucherType("V", kind, Decimal(qty), Decimal("50"), max_devices), BASE)
def ev(kind, minute, mac="AA", amount="0", seq=0):
    return Event("V-1", kind, mac, BASE + timedelta(minutes=minute), Decimal(amount), seq)

def test_e1_login_exactly_24_hours_after_activation_is_expired():
    v = make_voucher(); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN, 0), ev(EventType.LOGIN, 24*60, "BB")])
    assert any(x.event == "LOGIN_REJECTED" and x.reason == "EXPIRED" for x in logs)
    assert v.status is VoucherStatus.EXPIRED

def test_e2_shared_time_balance_closes_both_sessions_at_30_minutes():
    v = make_voucher(); e = VoucherEngine([v])
    events = [ev(EventType.LOGIN,0,"AA",seq=0), ev(EventType.LOGIN,0,"BB",seq=1)]
    for minute in (9, 18, 27):
        events.extend([ev(EventType.USAGE,minute,"AA",amount="0.1",seq=minute*2), ev(EventType.USAGE,minute,"BB",amount="0.1",seq=minute*2+1)])
    logs = e.process(events + [ev(EventType.LOGOUT,40,"AA")])
    cutoffs = [x for x in logs if x.event == "CUT_OFF"]
    assert len(cutoffs) == 1 and cutoffs[0].timestamp == BASE + timedelta(minutes=30)
    assert v.remaining == 0 and not e._active("V-1")

def test_e3_usage_after_idle_logout_is_rejected_without_deduction():
    v = make_voucher(VoucherKind.DATA, "10"); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN,0), ev(EventType.USAGE,11,amount="1")])
    assert any(x.event == "USAGE_ERROR" and x.reason == "NO_ACTIVE_SESSION" for x in logs)
    assert v.remaining == Decimal("10")

def test_e4_logout_for_unknown_session_is_logged_as_error():
    e = VoucherEngine([make_voucher()])
    logs = e.process([ev(EventType.LOGOUT,0)])
    assert logs[0].event == "LOGOUT_ERROR"
    assert logs[0].reason == "NO_ACTIVE_SESSION"

def test_e5_data_balance_is_capped_and_all_sessions_cut_off_at_usage_time():
    v = make_voucher(VoucherKind.DATA, "0.4"); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN,0), ev(EventType.USAGE,1,amount="1")])
    usage = next(x for x in logs if x.event == "USAGE")
    assert usage.amount == Decimal("0.4")
    assert v.remaining == 0 and not e._active("V-1")
    assert any(x.event == "CUT_OFF" and x.timestamp == BASE + timedelta(minutes=1) for x in logs)

def test_idle_timeout_refreshes_on_usage():
    v = make_voucher(VoucherKind.DATA, "10"); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN,0), ev(EventType.USAGE,9,amount="1"), ev(EventType.USAGE,18,amount="1")])
    e.finish(BASE + timedelta(minutes=29))
    assert not any(x.event == "USAGE_ERROR" for x in logs)
    assert any(x.event == "LOGOUT" and x.reason == "IDLE_TIMEOUT" and x.timestamp == BASE + timedelta(minutes=28) for x in logs)

def test_duplicate_login_is_ignored_and_concurrency_limit_rejects_extra_device():
    v = make_voucher(max_devices=1); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN,0,"AA",seq=0), ev(EventType.LOGIN,1,"AA",seq=1), ev(EventType.LOGIN,1,"BB",seq=2)])
    assert any(x.event == "LOGIN_IGNORED" for x in logs)
    assert any(x.event == "LOGIN_REJECTED" and x.reason == "DEVICE_LIMIT" for x in logs)

def test_login_after_idle_timeout_can_reopen_same_mac():
    v = make_voucher(VoucherKind.DATA, "10"); e = VoucherEngine([v])
    logs = e.process([ev(EventType.LOGIN,0), ev(EventType.LOGIN,11)])
    assert len([x for x in logs if x.event == "LOGIN" and x.reason == "ACCEPTED"]) == 2

def test_time_voucher_does_not_consume_balance_while_no_sessions_are_active():
    v = make_voucher(); e = VoucherEngine([v])
    e.process([ev(EventType.LOGIN,0), ev(EventType.LOGOUT,5), ev(EventType.LOGIN,20), ev(EventType.LOGOUT,25)])
    assert v.remaining == Decimal("50")
    assert v.consumed_device_seconds == Decimal("600")


def test_time_session_duration_is_rounded_up_to_whole_minutes():
    v = make_voucher(); e = VoucherEngine([v])
    e.process([ev(EventType.LOGIN,0), Event("V-1", EventType.LOGOUT, "AA", BASE + timedelta(seconds=61))])
    session = e.sessions[("V-1", "AA")]
    assert session.charged_minutes == 2

def test_time_cutoff_is_recalculated_when_active_device_count_changes():
    v = make_voucher(); e = VoucherEngine([v])
    logs = e.process([
        ev(EventType.LOGIN,0,"AA",seq=0), ev(EventType.LOGIN,0,"BB",seq=1),
        ev(EventType.USAGE,9,"AA",amount="0.1"), ev(EventType.USAGE,9,"BB",amount="0.1"),
        ev(EventType.LOGOUT,10,"AA"), ev(EventType.USAGE,18,"BB",amount="0.1"),
        ev(EventType.USAGE,27,"BB",amount="0.1"), ev(EventType.USAGE,36,"BB",amount="0.1"),
        ev(EventType.USAGE,45,"BB",amount="0.1"), ev(EventType.LOGOUT,51,"BB"),
    ])
    cutoff = next(x for x in logs if x.event == "CUT_OFF")
    assert cutoff.timestamp == BASE + timedelta(minutes=50)
