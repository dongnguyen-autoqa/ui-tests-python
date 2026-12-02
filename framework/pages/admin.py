"""Page objects of the admin site: login, vehicles, add vehicle, loan applications."""
from dataclasses import dataclass
from decimal import Decimal

from .base_page import BasePage, by_test, money


@dataclass(frozen=True)
class VehicleRow:
    id: int
    title: str
    price: Decimal
    status: str


@dataclass(frozen=True)
class ApplicationRow:
    id: int
    applicant: str
    vehicle: str
    status: str
    offers: int
    best_offer: str


class AdminLoginPage(BasePage):
    path = r"/admin/login$"

    @classmethod
    def open(cls, driver, base_url, path="/admin/login"):
        return super().open(driver, base_url, path)

    def log_in(self, username, password):
        self._submit(username, password)
        return AdminVehiclesPage(self.driver, self.base_url)

    def log_in_expecting_error(self, username, password):
        self.type("username", username)
        self.type("password", password)
        self.click_and_wait_for_reload("login-button")
        return AdminLoginPage(self.driver, self.base_url)

    def _submit(self, username, password):
        self.type("username", username)
        self.type("password", password)
        self.find("login-button").click()

    def error(self):
        return self.text("login-error")


class AdminPage(BasePage):
    """Pages behind the admin login share the top navigation."""

    def go_to_vehicles(self):
        self.find("nav-vehicles").click()
        return AdminVehiclesPage(self.driver, self.base_url)

    def go_to_applications(self):
        self.find("nav-applications").click()
        return AdminApplicationsPage(self.driver, self.base_url)

    def log_out(self):
        self.find("logout-button").click()
        return AdminLoginPage(self.driver, self.base_url)


class AdminVehiclesPage(AdminPage):
    path = r"/admin$"

    def rows(self):
        found = []
        for row in self.find_all("vehicle-row"):
            cell = lambda name: row.find_element(*by_test(name)).text  # noqa: E731
            found.append(VehicleRow(int(row.get_attribute("data-vehicle-id")), cell("row-title"),
                                    money(cell("row-price")), cell("row-status")))
        return found

    def row(self, title):
        matches = [r for r in self.rows() if r.title == title]
        assert len(matches) == 1, f"Expected one row titled {title!r}, found {len(matches)}"
        return matches[0]

    def mark_sold(self, vehicle_id):
        row = self.driver.find_element("css selector", f'[data-test="vehicle-row"][data-vehicle-id="{vehicle_id}"]')
        html = self.driver.find_element("tag name", "html")
        row.find_element(*by_test("mark-sold")).click()
        self.wait.until(lambda d: html.id != d.find_element("tag name", "html").id)
        return AdminVehiclesPage(self.driver, self.base_url)

    def add_vehicle(self):
        self.find("add-vehicle").click()
        return NewVehiclePage(self.driver, self.base_url)


class NewVehiclePage(AdminPage):
    path = r"/admin/vehicles/new$"

    def fill(self, make="", model="", year="", mileage="", price=""):
        for name, value in (("make", make), ("model", model), ("year", year), ("mileage", mileage), ("price", price)):
            self.type(name, value)
        return self

    def save(self):
        self.find("save-vehicle").click()
        return AdminVehiclesPage(self.driver, self.base_url)

    def save_expecting_errors(self):
        self.click_and_wait_for_reload("save-vehicle")
        return NewVehiclePage(self.driver, self.base_url)

    def errors(self):
        return [e.text for e in self.find_all("form-error")]


class AdminApplicationsPage(AdminPage):
    path = r"/admin/applications$"

    def rows(self):
        found = []
        for row in self.find_all("application-row"):
            cell = lambda name: row.find_element(*by_test(name)).text  # noqa: E731
            found.append(ApplicationRow(int(cell("app-id")), cell("app-applicant"), cell("app-vehicle"),
                                        cell("app-status"), int(cell("app-offers")), cell("app-best")))
        return found
