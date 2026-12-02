"""Fictional lenders and their approval rules. A loan application is sent to every lender;
each one approves or declines it on its own rules, and the approved offers are shown to the buyer."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
MIN_AMOUNT_FINANCED = Decimal("3000")
TERMS = (36, 48, 60, 72)


@dataclass(frozen=True)
class Lender:
    name: str
    apr: Decimal              # yearly rate in percent
    min_credit_score: int
    max_term_months: int
    min_vehicle_year: int = 0
    min_down_payment_pct: Decimal = Decimal("0")

    def decline_reason(self, credit_score, term_months, vehicle_year, price, down_payment):
        if credit_score < self.min_credit_score:
            return f"credit score below {self.min_credit_score}"
        if term_months > self.max_term_months:
            return f"term longer than {self.max_term_months} months"
        if vehicle_year < self.min_vehicle_year:
            return f"vehicle older than {self.min_vehicle_year}"
        if down_payment * 100 < price * self.min_down_payment_pct:
            return f"down payment below {self.min_down_payment_pct}% of the price"
        return None


LENDERS = (
    Lender("Prime Demo Bank", Decimal("6.49"), min_credit_score=720, max_term_months=72),
    Lender("Demo Credit Union", Decimal("8.99"), min_credit_score=660, max_term_months=60, min_vehicle_year=2019),
    Lender("Second Chance Demo Finance", Decimal("14.99"), min_credit_score=580, max_term_months=72,
           min_down_payment_pct=Decimal("15")),
)


def monthly_payment(amount, apr_percent, term_months):
    """Standard amortized loan payment, rounded half up to cents."""
    amount, apr = Decimal(amount), Decimal(apr_percent)
    rate = apr / Decimal(1200)
    if rate == 0:
        return (amount / term_months).quantize(CENT, rounding=ROUND_HALF_UP)
    payment = amount * rate / (1 - (1 + rate) ** -term_months)
    return payment.quantize(CENT, rounding=ROUND_HALF_UP)


def send_to_lenders(credit_score, term_months, vehicle_year, price, down_payment):
    """Returns (offers, declines). Offers are sorted by monthly payment, lowest first."""
    amount = Decimal(price) - Decimal(down_payment)
    offers, declines = [], []
    for lender in LENDERS:
        reason = lender.decline_reason(credit_score, term_months, vehicle_year, Decimal(price), Decimal(down_payment))
        if reason:
            declines.append({"lender": lender.name, "reason": reason})
        else:
            offers.append({
                "lender": lender.name,
                "apr": str(lender.apr),
                "term_months": term_months,
                "amount_financed": str(amount.quantize(CENT)),
                "monthly_payment": str(monthly_payment(amount, lender.apr, term_months)),
            })
    offers.sort(key=lambda offer: Decimal(offer["monthly_payment"]))
    return offers, declines
