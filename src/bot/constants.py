from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    """Backport of StrEnum for Python < 3.11."""
    pass


class UserRole(StrEnum):
    CLIENT = "client"
    MASTER = "master"
    ADMIN = "admin"


class BookingStatus(StrEnum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED_BY_CLIENT = "cancelled_by_client"
    CANCELLED_BY_MASTER = "cancelled_by_master"
    NO_SHOW = "no_show"
    EXPIRED = "expired"


BOOKING_STATUS_LABELS: dict[str, str] = {
    BookingStatus.PENDING_PAYMENT: "⏳ Ожидает оплаты",
    BookingStatus.CONFIRMED: "✅ Подтверждена",
    BookingStatus.IN_PROGRESS: "🔄 В процессе",
    BookingStatus.COMPLETED: "✔️ Выполнена",
    BookingStatus.CANCELLED_BY_CLIENT: "❌ Отменена клиентом",
    BookingStatus.CANCELLED_BY_MASTER: "❌ Отменена мастером",
    BookingStatus.NO_SHOW: "🚫 Неявка",
    BookingStatus.EXPIRED: "⏰ Истекла",
}


class PaymentType(StrEnum):
    DEPOSIT = "deposit"
    SUBSCRIPTION = "subscription"
    REFUND = "refund"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"
    FAILED = "failed"


class PaymentProvider(StrEnum):
    CLICK = "click"
    PAYME = "payme"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class BillingPeriod(StrEnum):
    MONTHLY = "monthly"
    YEARLY = "yearly"


# Subscription plan limits
FREE_MAX_SERVICES = 3
FREE_MAX_BOOKINGS_PER_MONTH = 20
PRO_MAX_SERVICES = 10
PRO_MAX_BOOKINGS_PER_MONTH = 100
UNLIMITED = -1

# Slot calculation
SLOT_STEP_MINUTES = 15

# Booking expiration
PENDING_PAYMENT_EXPIRY_MINUTES = 15

# Deep link prefix
MASTER_LINK_PREFIX = "m_"

# Reminders
REMINDER_CHECK_INTERVAL_MINUTES = 5
REMINDER_HOURS = [24, 1]
