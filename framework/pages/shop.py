"""Page objects of the shop site: search, car details, financing application and its result."""
from dataclasses import dataclass
from decimal import Decimal

from .base_page import BasePage, by_test, money


@dataclass(frozen=True)
class CarCard:
    id: int
    title: str
    price: Decimal
    mileage: int

    @property
    def year(self):
        return int(self.title.split()[0])

    @property
    def make(self):
        return self.title.split()[1]


@dataclass(frozen=True)
class Offer:
    lender: str
    apr: Decimal
    term_months: int
    amount_financed: Decimal
    monthly_payment: Decimal


class SearchPage(BasePage):
    path = r"/(\?.*)?$"

    @classmethod
    def open(cls, driver, base_url, path="/"):
        return super().open(driver, base_url, path)

    def search(self, make=None, max_price=None, min_year=None, sort=None):
        """Sets the given filters (others are left as they are) and runs the search."""
        if make is not None:
            self.choose("filter-make", make)
        if max_price is not None:
            self.type("filter-max-price", max_price)
        if min_year is not None:
            self.type("filter-min-year", min_year)
        if sort is not None:
            self.choose("sort", sort)
        self.click_and_wait_for_reload("search-button")
        return SearchPage(self.driver, self.base_url)

    def cars(self):
        cards = []
        for card in self.find_all("vehicle-card"):
            mileage = card.find_element(*by_test("vehicle-mileage")).text
            cards.append(CarCard(
                id=int(card.get_attribute("data-vehicle-id")),
                title=card.find_element(*by_test("vehicle-title")).text,
                price=money(card.find_element(*by_test("vehicle-price")).text),
                mileage=int(mileage.replace(",", "").replace(" mi", "")),
            ))
        return cards

    def result_count(self):
        return self.text("result-count")

    def shows_no_results_message(self):
        return self.exists("no-results")

    def makes_in_filter(self):
        options = self.find("filter-make").find_elements("tag name", "option")
        return [o.get_attribute("value") for o in options if o.get_attribute("value")]

    def open_car(self, title):
        for link in self.find_all("vehicle-title"):
            if link.text == title:
                link.click()
                return VehiclePage(self.driver, self.base_url)
        raise AssertionError(f"No car titled {title!r} in the results")


class VehiclePage(BasePage):
    path = r"/vehicles/\d+$"
    ready = "vehicle-heading"

    @classmethod
    def open_id(cls, driver, base_url, vehicle_id):
        return cls.open(driver, base_url, f"/vehicles/{vehicle_id}")

    def title(self):
        return self.text("vehicle-heading")

    def price(self):
        return money(self.text("vehicle-price"))

    def can_apply(self):
        return self.exists("apply-button")

    def shows_sold_notice(self):
        return self.exists("sold-notice")

    def apply_for_financing(self):
        self.find("apply-button").click()
        return ApplyPage(self.driver, self.base_url)


class ApplyPage(BasePage):
    path = r"/vehicles/\d+/apply$"
    FIELDS = ("full_name", "email", "credit_score", "down_payment")

    def fill(self, full_name="", email="", credit_score="", down_payment="", term_months=60):
        values = {"full_name": full_name, "email": email, "credit_score": credit_score, "down_payment": down_payment}
        for field, value in values.items():
            self.type(field.replace("_", "-"), value)
        self.choose("term-months", term_months)
        return self

    def submit(self):
        """Submits a valid application and returns the result page."""
        self.find("submit-application").click()
        return ResultPage(self.driver, self.base_url)

    def submit_expecting_errors(self):
        self.click_and_wait_for_reload("submit-application")
        return ApplyPage(self.driver, self.base_url)

    def errors(self):
        """Returns {field: message} for the fields that show an error."""
        found = {}
        for field in (*self.FIELDS, "term_months"):
            elements = self.find_all("error-" + field.replace("_", "-"))
            if elements:
                found[field] = elements[0].text
        return found

    def value_of(self, field):
        return self.find(field.replace("_", "-")).get_attribute("value")


class ResultPage(BasePage):
    path = r"/applications/\d+$"

    def application_id(self):
        return int(self.text("application-id"))

    def summary(self):
        return self.text("result-summary")

    def offers(self):
        rows = []
        for row in self.find_all("offer-row"):
            cell = lambda name: row.find_element(*by_test(name)).text  # noqa: E731
            rows.append(Offer(
                lender=cell("offer-lender"),
                apr=Decimal(cell("offer-apr").rstrip("%")),
                term_months=int(cell("offer-term").split()[0]),
                amount_financed=money(cell("offer-amount")),
                monthly_payment=money(cell("offer-monthly")),
            ))
        return rows
