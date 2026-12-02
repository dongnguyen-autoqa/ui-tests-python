"""Fixtures shared by the UI and API tests.

- ``demo_server``: the demo app, started once per test session (once per worker with pytest-xdist).
- ``clean_data``: every test starts from the same seed data.
- ``driver``: a fresh browser per UI test; a screenshot is attached to the report when a test fails.
- ``api``: a requests session pointed at the demo app.
"""
import os
from pathlib import Path
import re

import allure
import pytest
import requests

from demo_app.main import ADMIN_API_KEY, ADMIN_PASSWORD, ADMIN_USER
from framework.driver import create_driver
from framework.server import DemoServer

SCREENSHOTS = Path(__file__).resolve().parents[1] / "artifacts" / "screenshots"


def pytest_addoption(parser):
    parser.addoption("--browser", default=os.environ.get("BROWSER", "chrome"), help="chrome, edge or firefox")
    parser.addoption("--headed", action="store_true", help="show the browser window")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    setattr(item, f"report_{report.when}", report)
    return report


@pytest.fixture(scope="session")
def demo_server():
    server = DemoServer().start()
    yield server
    server.stop()


@pytest.fixture(autouse=True)
def clean_data(demo_server):
    demo_server.store.reset()


@pytest.fixture
def base_url(demo_server):
    return demo_server.base_url


@pytest.fixture
def admin_credentials():
    return ADMIN_USER, ADMIN_PASSWORD


@pytest.fixture
def driver(request, pytestconfig):
    browser = create_driver(pytestconfig.getoption("--browser"), headless=not pytestconfig.getoption("--headed"))
    yield browser
    report = getattr(request.node, "report_call", None)
    if report is not None and report.failed:
        SCREENSHOTS.mkdir(parents=True, exist_ok=True)
        png = browser.get_screenshot_as_png()
        safe_name = re.sub(r"[^\w.-]+", "_", request.node.name)  # parameters can contain / or :
        (SCREENSHOTS / f"{safe_name}.png").write_bytes(png)
        allure.attach(png, name="screenshot on failure", attachment_type=allure.attachment_type.PNG)
        allure.attach(browser.page_source, name="page source", attachment_type=allure.attachment_type.HTML)
    browser.quit()


class Api(requests.Session):
    """requests.Session that takes paths instead of full URLs."""

    def __init__(self, base_url, admin_key):
        super().__init__()
        self.base_url = base_url
        self.admin_headers = {"X-Api-Key": admin_key}

    def request(self, method, url, *args, **kwargs):
        kwargs.setdefault("timeout", 10)
        return super().request(method, self.base_url + url, *args, **kwargs)


@pytest.fixture
def api(base_url):
    with Api(base_url, ADMIN_API_KEY) as session:
        yield session
