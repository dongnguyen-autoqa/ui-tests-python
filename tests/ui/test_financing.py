"""Shop site: applying for financing. Each application is sent to three lenders,
and each lender approves or declines it on its own rules."""
import pytest

from framework.pages import AdminLoginPage, VehiclePage
from tests.data import (APR, CAMRY_2021, CREDIT_UNION, GOOD_APPLICANT, PRIME, RAV4_2018, SECOND_CHANCE,
                        expected_monthly_payment)

pytestmark = pytest.mark.ui


def open_application(driver, base_url, car):
    return VehiclePage.open_id(driver, base_url, car["id"]).apply_for_financing()


@pytest.mark.smoke
def test_good_credit_gets_offers_from_every_lender(driver, base_url):
    form = open_application(driver, base_url, CAMRY_2021)

    result = form.fill(**GOOD_APPLICANT).submit()

    assert result.summary() == "3 lenders approved your application."
    offers = result.offers()
    assert [o.lender for o in offers] == [PRIME, CREDIT_UNION, SECOND_CHANCE], "cheapest monthly payment first"
    amount = CAMRY_2021["price"] - GOOD_APPLICANT["down_payment"]
    for offer in offers:
        assert offer.amount_financed == amount
        assert offer.term_months == 60
        assert offer.apr == APR[offer.lender]
        assert offer.monthly_payment == expected_monthly_payment(amount, offer.apr, 60), offer.lender


@pytest.mark.parametrize("car, credit_score, down_payment, term, lenders", [
    pytest.param(CAMRY_2021, 700, 5000, 60, [CREDIT_UNION, SECOND_CHANCE], id="score-700-misses-prime"),
    pytest.param(CAMRY_2021, 700, 1000, 60, [CREDIT_UNION], id="small-down-payment-misses-second-chance"),
    pytest.param(CAMRY_2021, 750, 5000, 72, [PRIME, SECOND_CHANCE], id="72-months-misses-credit-union"),
    pytest.param(RAV4_2018, 750, 5000, 60, [PRIME, SECOND_CHANCE], id="2018-car-misses-credit-union"),
    pytest.param(CAMRY_2021, 600, 5000, 60, [SECOND_CHANCE], id="score-600-only-second-chance"),
])
def test_each_lender_applies_its_own_rules(driver, base_url, car, credit_score, down_payment, term, lenders):
    form = open_application(driver, base_url, car)

    result = form.fill("Ben Cruz", "ben@example.com", credit_score, down_payment, term).submit()

    assert [o.lender for o in result.offers()] == lenders


def test_application_without_any_approval_is_declined(driver, base_url):
    form = open_application(driver, base_url, CAMRY_2021)

    result = form.fill("Cara Diaz", "cara@example.com", 550, 5000, 60).submit()

    assert result.summary() == "No lender could approve this application."
    assert result.offers() == []


def test_empty_form_shows_an_error_for_every_required_field(driver, base_url):
    form = open_application(driver, base_url, CAMRY_2021).submit_expecting_errors()

    assert form.errors() == {
        "full_name": "Full name is required",
        "email": "Enter a valid email address",
        "credit_score": "Credit score must be between 300 and 850",
        "down_payment": "Enter a down payment amount (0 is allowed)",
    }


@pytest.mark.parametrize("field, value, message", [
    ("email", "ann.lee@", "Enter a valid email address"),
    ("credit_score", 900, "Credit score must be between 300 and 850"),
    ("down_payment", 20000, "Amount financed must be at least $3,000.00"),
    ("down_payment", -1, "Down payment must be 0 or more"),
    ("down_payment", "NaN", "Enter a down payment amount (0 is allowed)"),
    ("credit_score", "abc", "Credit score must be between 300 and 850"),
])
def test_invalid_value_is_rejected_and_the_form_keeps_the_input(driver, base_url, field, value, message):
    data = {**GOOD_APPLICANT, field: value}
    form = open_application(driver, base_url, CAMRY_2021).fill(**data).submit_expecting_errors()

    assert form.errors() == {field: message}
    assert form.value_of("full_name") == GOOD_APPLICANT["full_name"]
    assert form.value_of(field) == str(value)


def test_zero_down_payment_is_accepted(driver, base_url):
    form = open_application(driver, base_url, CAMRY_2021)

    result = form.fill("Dana Ito", "dana@example.com", 750, 0, 60).submit()

    offers = result.offers()
    assert [o.lender for o in offers] == [PRIME, CREDIT_UNION], "Second Chance needs 15% down"
    assert all(o.amount_financed == CAMRY_2021["price"] for o in offers)


def test_admin_sees_the_new_application(driver, base_url, admin_credentials):
    result = open_application(driver, base_url, CAMRY_2021).fill(**GOOD_APPLICANT).submit()
    application_id = result.application_id()

    applications = AdminLoginPage.open(driver, base_url).log_in(*admin_credentials).go_to_applications()

    row = next(r for r in applications.rows() if r.id == application_id)
    assert row.applicant == GOOD_APPLICANT["full_name"]
    assert row.vehicle == CAMRY_2021["title"]
    assert row.status == "approved"
    assert row.offers == 3
    assert row.best_offer.startswith(PRIME)


def test_sold_car_cannot_be_financed(driver, base_url, api):
    api.post(f"/api/vehicles/{CAMRY_2021['id']}/sold", headers=api.admin_headers).raise_for_status()

    details = VehiclePage.open_id(driver, base_url, CAMRY_2021["id"])
    assert details.shows_sold_notice()
    assert not details.can_apply()

    driver.get(f"{base_url}/vehicles/{CAMRY_2021['id']}/apply")
    sent_back = VehiclePage(driver, base_url)  # fails unless the apply page redirected to the car page
    assert sent_back.shows_sold_notice()
