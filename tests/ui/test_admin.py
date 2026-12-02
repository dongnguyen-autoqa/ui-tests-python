"""Admin site: login, adding cars, marking cars as sold."""
from decimal import Decimal

import pytest
import requests

from framework.pages import AdminLoginPage, SearchPage, VehiclePage
from tests.data import CAMRY_2021, SEED_CAR_COUNT

pytestmark = pytest.mark.ui


@pytest.mark.parametrize("path", ["/admin", "/admin/applications", "/admin/vehicles/new"])
def test_admin_pages_need_a_login(driver, base_url, path):
    driver.get(base_url + path)

    AdminLoginPage(driver, base_url)  # fails unless the browser was sent to the login page


@pytest.mark.parametrize("username, password", [
    ("admin", "wrong-password"),
    ("someone", "demo-admin-pass"),
    ("", ""),
])
def test_wrong_credentials_are_refused(driver, base_url, username, password):
    page = AdminLoginPage.open(driver, base_url).log_in_expecting_error(username, password)

    assert page.error() == "Invalid username or password"


@pytest.mark.smoke
def test_added_car_appears_on_the_shop_site(driver, base_url, admin_credentials):
    vehicles = AdminLoginPage.open(driver, base_url).log_in(*admin_credentials)

    vehicles = vehicles.add_vehicle().fill("Mazda", "CX-5 Touring", 2020, 45000, "19995").save()

    row = vehicles.row("2020 Mazda CX-5 Touring")
    assert row.status == "available"
    search = SearchPage.open(driver, base_url).search(make="Mazda")
    assert [(car.title, car.price) for car in search.cars()] == [("2020 Mazda CX-5 Touring", Decimal("19995"))]


def test_invalid_car_is_not_saved(driver, base_url, admin_credentials):
    form = AdminLoginPage.open(driver, base_url).log_in(*admin_credentials).add_vehicle()

    form = form.fill("Mazda", "", 1850, 45000, "-5").save_expecting_errors()

    assert form.errors() == ["Check the model", "Check the price", "Check the year"]
    assert len(form.go_to_vehicles().rows()) == SEED_CAR_COUNT


def test_car_marked_sold_leaves_the_shop_site(driver, base_url, admin_credentials):
    vehicles = AdminLoginPage.open(driver, base_url).log_in(*admin_credentials)

    vehicles = vehicles.mark_sold(CAMRY_2021["id"])

    assert vehicles.row(CAMRY_2021["title"]).status == "sold"
    titles = [car.title for car in SearchPage.open(driver, base_url).cars()]
    assert CAMRY_2021["title"] not in titles
    assert len(titles) == SEED_CAR_COUNT - 1
    assert VehiclePage.open_id(driver, base_url, CAMRY_2021["id"]).shows_sold_notice()


def test_logging_out_ends_the_session(driver, base_url, admin_credentials):
    vehicles = AdminLoginPage.open(driver, base_url).log_in(*admin_credentials)
    old_cookie = driver.get_cookie("admin_session")["value"]

    vehicles.log_out()
    driver.get(base_url + "/admin")
    AdminLoginPage(driver, base_url)

    # The browser no longer has the cookie; the server must also refuse it if someone replays it.
    replay = requests.get(base_url + "/admin", cookies={"admin_session": old_cookie},
                          allow_redirects=False, timeout=10)
    assert replay.status_code == 303
    assert replay.headers["location"] == "/admin/login"
