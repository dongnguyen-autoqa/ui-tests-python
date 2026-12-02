"""Shared helpers for every page object. Pages hold locators and actions; tests hold the asserts."""
from decimal import Decimal
import re

from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

DEFAULT_TIMEOUT = 10


def by_test(name):
    """Locator for the ``data-test`` attribute, which does not change with styling."""
    return By.CSS_SELECTOR, f'[data-test="{name}"]'


def money(text):
    """Reads ``$21,900.00`` as Decimal('21900.00')."""
    match = re.search(r"\$([\d,]+(?:\.\d{2})?)", text)
    if not match:
        raise ValueError(f"No dollar amount in {text!r}")
    return Decimal(match.group(1).replace(",", ""))


class BasePage:
    #: part of the URL path that identifies the page; checked when the page object is created
    path = None
    #: data-test name of an element that is only shown once the page is ready
    ready = "page-title"

    def __init__(self, driver, base_url):
        self.driver = driver
        self.base_url = base_url
        self.wait = WebDriverWait(driver, DEFAULT_TIMEOUT)
        if self.path:
            self.wait.until(lambda d: re.search(self.path, d.current_url),
                            f"{type(self).__name__}: URL never matched {self.path}")
        # The URL can change before the new document is built; reading elements too early can hit
        # nodes of a document that is being replaced ("Node ... does not belong to the document").
        # The script itself can fail during the switch, so those errors are retried, not raised.
        WebDriverWait(driver, DEFAULT_TIMEOUT, ignored_exceptions=(WebDriverException,)).until(
            lambda d: d.execute_script("return document.readyState") == "complete",
            f"{type(self).__name__}: page did not finish loading")
        self.wait.until(EC.visibility_of_element_located(by_test(self.ready)),
                        f"{type(self).__name__}: '{self.ready}' never became visible")

    @classmethod
    def open(cls, driver, base_url, path=""):
        driver.get(base_url + path)
        return cls(driver, base_url)

    def find(self, name):
        return self.wait.until(EC.visibility_of_element_located(by_test(name)))

    def find_all(self, name, within=None):
        return (within or self.driver).find_elements(*by_test(name))

    def exists(self, name):
        return len(self.find_all(name)) > 0

    def text(self, name):
        return self.find(name).text

    def type(self, name, value):
        field = self.find(name)
        field.clear()
        if value is not None and value != "":  # 0 is a real value and must be typed
            field.send_keys(str(value))

    def choose(self, name, value):
        Select(self.find(name)).select_by_value(str(value))

    def selected(self, name):
        return Select(self.find(name)).first_selected_option.get_attribute("value")

    def click_and_wait_for_reload(self, target):
        """Clicks a submit button (a data-test name or an element) and waits until the old page
        is gone, so the next read cannot see the page that was shown before the click."""
        html = self.driver.find_element(By.TAG_NAME, "html")
        (self.find(target) if isinstance(target, str) else target).click()
        self.wait.until(EC.staleness_of(html), f"Page did not reload after clicking {target!r}")
        # The caller then creates the next page object, which waits until the new page has loaded.
