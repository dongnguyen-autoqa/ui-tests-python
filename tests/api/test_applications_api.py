"""JSON API: loan applications and the lender decisions."""
from decimal import Decimal

import pytest

from tests.data import (APR, CAMRY_2021, CREDIT_UNION, GOOD_APPLICANT, PRIME, SECOND_CHANCE,
                        expected_monthly_payment)

pytestmark = pytest.mark.api


def application(**changes):
    return {"vehicle_id": CAMRY_2021["id"], **GOOD_APPLICANT, **changes}


@pytest.mark.smoke
def test_application_is_sent_to_every_lender(api):
    response = api.post("/api/applications", json=application())

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "approved"
    assert [o["lender"] for o in body["offers"]] == [PRIME, CREDIT_UNION, SECOND_CHANCE]
    assert body["declines"] == []


def test_every_offer_has_the_right_monthly_payment(api):
    body = api.post("/api/applications", json=application(down_payment=2500, term_months=48)).json()

    amount = CAMRY_2021["price"] - 2500
    for offer in body["offers"]:
        assert Decimal(offer["apr"]) == APR[offer["lender"]]
        assert Decimal(offer["amount_financed"]) == amount
        assert Decimal(offer["monthly_payment"]) == expected_monthly_payment(amount, offer["apr"], 48), offer


def test_declines_give_a_reason_per_lender(api):
    body = api.post("/api/applications", json=application(credit_score=600, down_payment=1000)).json()

    assert body["status"] == "declined"
    assert body["offers"] == []
    assert body["declines"] == [
        {"lender": PRIME, "reason": "credit score below 720"},
        {"lender": CREDIT_UNION, "reason": "credit score below 660"},
        {"lender": SECOND_CHANCE, "reason": "down payment below 15% of the price"},
    ]


def test_application_can_be_read_back(api):
    created = api.post("/api/applications", json=application()).json()

    stored = api.get(f"/api/applications/{created['id']}")

    assert stored.status_code == 200
    assert stored.json() == created


def test_invalid_application_lists_every_bad_field(api):
    body = application(full_name=" ", email="no-at-sign", credit_score=299, term_months=84)

    response = api.post("/api/applications", json=body)

    assert response.status_code == 422
    assert set(response.json()["errors"]) == {"full_name", "email", "credit_score", "term_months"}


@pytest.mark.parametrize("credit_score, accepted", [(299, False), (300, True), (850, True), (851, False)])
def test_credit_score_boundaries(api, credit_score, accepted):
    response = api.post("/api/applications", json=application(credit_score=credit_score))

    assert response.status_code == (201 if accepted else 422)


@pytest.mark.parametrize("down_payment, accepted", [
    (CAMRY_2021["price"] - 3000, True),       # exactly the minimum amount financed
    (CAMRY_2021["price"] - Decimal("2999.99"), False),
    (0, True),
    (-1, False),
], ids=["finance-3000", "finance-2999.99", "zero-down", "negative-down"])
def test_down_payment_boundaries(api, down_payment, accepted):
    response = api.post("/api/applications", json=application(down_payment=str(down_payment)))

    assert response.status_code == (201 if accepted else 422)


def test_sold_vehicle_cannot_be_financed(api):
    api.post(f"/api/vehicles/{CAMRY_2021['id']}/sold", headers=api.admin_headers).raise_for_status()

    response = api.post("/api/applications", json=application())

    assert response.status_code == 409


def test_unknown_vehicle_and_unknown_application_are_not_found(api):
    assert api.post("/api/applications", json=application(vehicle_id=999)).status_code == 404
    assert api.get("/api/applications/999999").status_code == 404
