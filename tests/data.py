"""Test data and an independent payment formula. The formula is written again here on purpose,
so a bug in the app's own calculation cannot make its own test pass."""
from decimal import ROUND_HALF_UP, Decimal

CAMRY_2021 = {"id": 1, "title": "2021 Toyota Camry SE", "price": Decimal("21900")}
RAV4_2018 = {"id": 4, "title": "2018 Toyota RAV4 LE", "price": Decimal("19750")}
SEED_CAR_COUNT = 10

PRIME = "Prime Demo Bank"
CREDIT_UNION = "Demo Credit Union"
SECOND_CHANCE = "Second Chance Demo Finance"
APR = {PRIME: Decimal("6.49"), CREDIT_UNION: Decimal("8.99"), SECOND_CHANCE: Decimal("14.99")}

GOOD_APPLICANT = {"full_name": "Ann Lee", "email": "ann.lee@example.com", "credit_score": 750,
                  "down_payment": 5000, "term_months": 60}


def expected_monthly_payment(amount, apr_percent, months):
    amount, monthly_rate = Decimal(amount), Decimal(apr_percent) / 100 / 12
    factor = (1 + monthly_rate) ** months
    return (amount * monthly_rate * factor / (factor - 1)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
