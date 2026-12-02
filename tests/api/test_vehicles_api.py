"""JSON API: vehicle search and the admin writes (API key needed)."""
from decimal import Decimal

import pytest

from tests.data import CAMRY_2021, SEED_CAR_COUNT

pytestmark = pytest.mark.api

VEHICLE_FIELDS = {"id", "make", "model", "year", "mileage", "price", "status"}
NEW_CAR = {"make": "Kia", "model": "Sportage LX", "year": 2022, "mileage": 15000, "price": "23400.00"}


@pytest.mark.smoke
def test_search_returns_every_available_vehicle(api):
    response = api.get("/api/vehicles")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == len(body["vehicles"]) == SEED_CAR_COUNT
    for vehicle in body["vehicles"]:
        assert set(vehicle) == VEHICLE_FIELDS
        assert vehicle["status"] == "available"


@pytest.mark.parametrize("params, check", [
    ({"make": "toyota"}, lambda v: v["make"] == "Toyota"),
    ({"max_price": "15000"}, lambda v: Decimal(v["price"]) <= 15000),
    ({"min_year": 2020}, lambda v: v["year"] >= 2020),
    ({"max_mileage": 40000}, lambda v: v["mileage"] <= 40000),
    ({"make": "Ford", "min_year": 2020}, lambda v: v["make"] == "Ford" and v["year"] >= 2020),
], ids=["make-any-case", "max-price", "min-year", "max-mileage", "make-and-year"])
def test_filters(api, params, check):
    vehicles = api.get("/api/vehicles", params=params).json()["vehicles"]

    assert vehicles, f"no vehicles for {params}"
    assert all(check(v) for v in vehicles)
    every = api.get("/api/vehicles").json()["vehicles"]
    assert len(vehicles) == sum(1 for v in every if check(v)), "a matching vehicle is missing"


@pytest.mark.parametrize("sort, key, descending", [
    ("price_asc", lambda v: Decimal(v["price"]), False),
    ("price_desc", lambda v: Decimal(v["price"]), True),
    ("year_desc", lambda v: v["year"], True),
    ("mileage_asc", lambda v: v["mileage"], False),
])
def test_sort(api, sort, key, descending):
    values = [key(v) for v in api.get("/api/vehicles", params={"sort": sort}).json()["vehicles"]]

    assert len(values) == SEED_CAR_COUNT
    assert values == sorted(values, reverse=descending)


@pytest.mark.parametrize("value", ["NaN", "Infinity"])
def test_max_price_that_is_not_finite_is_rejected(api, value):
    response = api.get("/api/vehicles", params={"max_price": value})

    assert response.status_code == 422


@pytest.mark.parametrize("value", ["NaN", "Infinity", "abc"])
def test_shop_page_survives_a_max_price_that_is_not_a_number(api, value):
    response = api.get("/", params={"max_price": value})

    assert response.status_code == 200


def test_unknown_sort_is_a_bad_request(api):
    response = api.get("/api/vehicles", params={"sort": "cheapest"})

    assert response.status_code == 400
    assert "price_asc" in response.json()["detail"]


def test_get_one_vehicle(api):
    response = api.get(f"/api/vehicles/{CAMRY_2021['id']}")

    assert response.status_code == 200
    assert response.json()["model"] == "Camry SE"
    assert Decimal(response.json()["price"]) == CAMRY_2021["price"]


def test_unknown_vehicle_is_not_found(api):
    assert api.get("/api/vehicles/999").status_code == 404


@pytest.mark.parametrize("headers, status", [
    ({}, 401),
    ({"X-Api-Key": "not-the-key"}, 403),
], ids=["no-key", "wrong-key"])
def test_adding_a_vehicle_needs_the_admin_key(api, headers, status):
    response = api.post("/api/vehicles", json=NEW_CAR, headers=headers)

    assert response.status_code == status
    assert api.get("/api/vehicles").json()["count"] == SEED_CAR_COUNT, "nothing should be stored"


def test_added_vehicle_can_be_read_back_and_found(api):
    created = api.post("/api/vehicles", json=NEW_CAR, headers=api.admin_headers)

    assert created.status_code == 201
    vehicle_id = created.json()["id"]
    stored = api.get(f"/api/vehicles/{vehicle_id}").json()
    assert {k: stored[k] for k in NEW_CAR if k != "price"} == {k: v for k, v in NEW_CAR.items() if k != "price"}
    assert Decimal(stored["price"]) == Decimal(NEW_CAR["price"])
    found = api.get("/api/vehicles", params={"make": "Kia"}).json()["vehicles"]
    assert [v["id"] for v in found] == [vehicle_id]


@pytest.mark.parametrize("field, value", [
    ("year", 1850), ("mileage", -1), ("price", "0"), ("make", ""), ("price", "19.999"),
])
def test_invalid_vehicle_is_rejected(api, field, value):
    response = api.post("/api/vehicles", json={**NEW_CAR, field: value}, headers=api.admin_headers)

    assert response.status_code == 422
    assert any(error["loc"][-1] == field for error in response.json()["detail"])
    assert api.get("/api/vehicles").json()["count"] == SEED_CAR_COUNT


def test_sold_vehicle_leaves_the_search(api):
    response = api.post(f"/api/vehicles/{CAMRY_2021['id']}/sold", headers=api.admin_headers)

    assert response.status_code == 200
    assert api.get(f"/api/vehicles/{CAMRY_2021['id']}").json()["status"] == "sold"
    ids = [v["id"] for v in api.get("/api/vehicles").json()["vehicles"]]
    assert CAMRY_2021["id"] not in ids
    assert len(ids) == SEED_CAR_COUNT - 1


def test_marking_sold_needs_the_admin_key(api):
    assert api.post(f"/api/vehicles/{CAMRY_2021['id']}/sold").status_code == 401
    assert api.get(f"/api/vehicles/{CAMRY_2021['id']}").json()["status"] == "available"
