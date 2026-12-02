"""Shop site: searching, filtering, sorting and opening a car."""
from decimal import Decimal

import pytest

from framework.pages import SearchPage
from tests.data import CAMRY_2021, SEED_CAR_COUNT

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_home_page_lists_every_available_car(driver, base_url):
    page = SearchPage.open(driver, base_url)

    assert len(page.cars()) == SEED_CAR_COUNT
    assert page.result_count() == f"{SEED_CAR_COUNT} cars found"


@pytest.mark.parametrize("make", ["Toyota", "Ford", "Subaru"])
def test_filter_by_make_shows_only_that_make(driver, base_url, make):
    page = SearchPage.open(driver, base_url).search(make=make)

    cars = page.cars()
    assert cars, f"no {make} cars found"
    assert {car.make for car in cars} == {make}
    assert page.selected("filter-make") == make, "the chosen make should stay selected"


def test_max_price_and_year_filters_combine(driver, base_url):
    page = SearchPage.open(driver, base_url).search(max_price="20000", min_year="2019")

    cars = page.cars()
    assert [car.title for car in cars] == ["2019 Nissan Altima SV", "2020 Honda Civic EX"]
    assert all(car.price <= Decimal("20000") and car.year >= 2019 for car in cars)


@pytest.mark.parametrize("sort, key, descending", [
    ("price_asc", lambda car: car.price, False),
    ("price_desc", lambda car: car.price, True),
    ("year_desc", lambda car: car.year, True),
    ("mileage_asc", lambda car: car.mileage, False),
])
def test_sort_orders_the_results(driver, base_url, sort, key, descending):
    # price_asc is also the default order; a server that ignored the sort choice is caught by the other cases.
    page = SearchPage.open(driver, base_url).search(sort=sort)

    assert page.selected("sort") == sort
    values = [key(car) for car in page.cars()]
    assert len(values) == SEED_CAR_COUNT
    assert values == sorted(values, reverse=descending)


@pytest.mark.parametrize("max_price", ["NaN", "Infinity", "abc"])
def test_max_price_that_is_not_a_number_is_ignored(driver, base_url, max_price):
    page = SearchPage.open(driver, base_url).search(max_price=max_price)

    assert len(page.cars()) == SEED_CAR_COUNT


def test_search_without_matches_says_so(driver, base_url):
    page = SearchPage.open(driver, base_url).search(max_price="1000")

    assert page.cars() == []
    assert page.shows_no_results_message()
    assert page.result_count() == "0 cars found"


def test_car_details_match_the_search_result(driver, base_url):
    search = SearchPage.open(driver, base_url)
    card = next(car for car in search.cars() if car.title == CAMRY_2021["title"])

    details = search.open_car(card.title)

    assert details.title() == card.title
    assert details.price() == card.price
    assert details.can_apply()
