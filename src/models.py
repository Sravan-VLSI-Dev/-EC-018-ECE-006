"""Small domain model for voucher and session accounting."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum

class VoucherKind(str, Enum):
    TIME = "TIME"
    DATA = "DATA"

class VoucherStatus(str, Enum):
    ISSUED = "ISSUED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    EXHAUSTED = "EXHAUSTED"

class SessionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"

@dataclass(frozen=True)
class VoucherType:
    """A reusable plan from which individual vouchers are issued."""
    code_prefix: str
    kind: VoucherKind
    quantity: Decimal
    price: Decimal
    max_devices: int

    def __post_init__(self) -> None:
        if not self.code_prefix.strip():
            raise ValueError("code_prefix must not be empty")
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.price < 0:
            raise ValueError("price cannot be negative")
        if self.max_devices < 1:
            raise ValueError("max_devices must be at least 1")

@dataclass
class Voucher:
    voucher_id: str
    voucher_type: VoucherType
    issued_at: datetime
    remaining: Decimal = field(init=False)
    status: VoucherStatus = VoucherStatus.ISSUED
    activated_at: datetime | None = None
    expires_at: datetime | None = None
    last_accounted_at: datetime | None = None
    # Exact accumulated device-seconds; reporting rounds per session separately.
    consumed_device_seconds: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        self.remaining = self.voucher_type.quantity

@dataclass
class Session:
    voucher_id: str
    mac_address: str
    login_at: datetime
    last_activity_at: datetime
    status: SessionStatus = SessionStatus.ACTIVE
    closed_at: datetime | None = None
    close_reason: str | None = None
    charged_minutes: int | None = None
    version: int = 0

    def close(self, at: datetime, reason: str) -> None:
        if self.status is SessionStatus.CLOSED:
            return
        self.status = SessionStatus.CLOSED
        self.closed_at = at
        self.close_reason = reason
        self.version += 1
