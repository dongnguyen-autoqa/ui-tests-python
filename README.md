# Used car marketplace tests (Python)

[![Tests](https://github.com/dongnguyen-autoqa/ui-tests-python/actions/workflows/tests.yml/badge.svg)](https://github.com/dongnguyen-autoqa/ui-tests-python/actions/workflows/tests.yml)

UI and API test automation in **Python, pytest and Selenium** for a small used car marketplace.
The marketplace is a demo app included in this repository (FastAPI), so the tests run anywhere with no external site:
the test session starts the app on a free local port and resets its data before every test.

The app and every name in it (dealership, lenders, people) are fictional.

## The app under test

| Part | What a user can do |
|---|---|
| Shop site | Search cars by make, max price and year; sort by price, year or mileage; open a car |
| Financing | Apply for a car loan. The application is sent to three lenders; each approves or declines it on its own rules, and the approved offers are listed with the monthly payment, cheapest first |
| Admin site | Log in, add a car, mark a car as sold, see every loan application and its best offer |
| JSON API | The same search and loan applications; adding cars and marking them sold needs an API key |

Lender rules:

| Lender | APR | Approves when |
|---|---|---|
| Prime Demo Bank | 6.49% | credit score 720 or more, term up to 72 months |
| Demo Credit Union | 8.99% | credit score 660 or more, term up to 60 months, car from 2019 or newer |
| Second Chance Demo Finance | 14.99% | credit score 580 or more, term up to 72 months, down payment at least 15% of the price |

An application is valid when the amount financed (price minus down payment) is at least $3,000, the credit score is between 300 and 850, and the term is 36, 48, 60 or 72 months.

## Tech stack

| Area | Tool |
|---|---|
| Language | Python 3.12 |
| Test runner | pytest (fixtures, parametrize, markers), pytest-xdist for parallel runs |
| Browser automation | Selenium 4 with the Page Object Model (Selenium Manager handles drivers) |
| API tests | requests |
| Reporting | Allure (`allure-pytest`) and JUnit XML; screenshot and page source attached when a UI test fails in its test body |
| CI | GitHub Actions, headless Chrome, 4 parallel workers |
| App under test | FastAPI + Jinja2, in memory |

## Project structure

```
demo_app/                     the marketplace under test
  main.py                     pages and JSON API
  lending.py                  lender rules and the monthly payment formula
  store.py                    in-memory data, reset before each test
  templates/                  HTML pages; elements carry data-test attributes
framework/
  server.py                   starts the app in a background thread on a free port
  driver.py                   Chrome, Edge or Firefox, headless by default
  pages/                      Page Objects: locators and actions, no asserts
    base_page.py              explicit waits, data-test locators, money parsing
    shop.py                   SearchPage, VehiclePage, ApplyPage, ResultPage
    admin.py                  AdminLoginPage, AdminVehiclesPage, NewVehiclePage, AdminApplicationsPage
tests/
  conftest.py                 fixtures: demo_server, clean_data, driver, api; screenshot on failure
  data.py                     test data and an independent copy of the payment formula
  ui/                         browser tests: search, financing, admin
  api/                        API tests: vehicles, applications
```

## Test coverage

84 tests: 41 UI, 43 API. Five are marked `smoke`.

| Area | Tests | What is checked |
|---|---|---|
| Search (UI) | 14 | All cars listed; filter by make (3 makes); price and year filters together; 4 sort orders checked against the page data; a max price that is not a number (`NaN`, `Infinity`, `abc`) is ignored instead of breaking the page; empty result message; details page matches the search result |
| Financing (UI) | 17 | Good credit gets 3 offers, cheapest first, each with the right APR, amount and monthly payment; 5 cases where one lender rule declines (score, down payment, term, car year); no approval at all; empty form shows every required field; 6 invalid values (including `NaN` and text) rejected while the form keeps the input; a zero down payment is accepted; the new application shows up in admin; a sold car cannot be financed |
| Admin (UI) | 10 | 3 admin pages redirect to login; 3 wrong credential cases; a new car appears on the shop site; an invalid car is not saved; a car marked sold leaves the search; logout ends the session on the server too (the old cookie is refused when sent again) |
| Vehicles (API) | 28 | Response fields; 5 filters checked against the full list; 4 sorts; unknown sort is 400; a max price of `NaN` or `Infinity` is 422 on the API and does not break the shop page; one vehicle and 404; adding needs the key (401, 403) and stores nothing without it; a new car is read back and found; 5 invalid bodies are 422; sold cars leave the search |
| Applications (API) | 15 | Sent to every lender; monthly payment of every offer; a decline reason per lender; read back; every bad field listed in one 422; credit score boundaries 299/300/850/851; amount financed boundaries ($3,000 vs $2,999.99, zero and negative down payment); sold car is 409; unknown car or application is 404 |

### Do the tests catch real bugs?

Eleven bugs were put into the app, one at a time, and the whole suite was run against each:

| Bug put into the app | Tests that failed |
|---|---|
| Offers sorted most expensive first | 7 |
| Credit union accepts 72-month loans | 1 |
| Monthly payment rounded down instead of half up | 2 |
| Sold cars still listed in the search | 2 |
| Minimum amount financed not checked | 2 |
| Loan applications page opens without logging in | 1 |
| Make filter is case sensitive | 1 |
| Down payment ignored in the amount financed | 2 |
| `NaN` accepted as a money amount (the page answers HTTP 500) | 3 |
| Logout deletes the browser cookie but the session stays valid on the server | 1 |
| Sort choice ignored (always price, low to high) | 6 |

Every bug was caught; with the app unchanged, all 84 tests pass. The last three were found in a code review, where the first version of the suite missed them; the tests that catch them were added afterwards.

## How to run

Requirements: Python 3.12 and Chrome (or Edge or Firefox).

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt

pytest                                 # everything, headless Chrome
pytest -n 4                            # 4 workers in parallel (about 40 s instead of about 2 min)
pytest -m smoke                        # smoke tests only
pytest -m api                          # API tests only, no browser
pytest --headed                        # watch the browser
pytest --browser edge                  # chrome, edge or firefox
```

To try the app by hand: `uvicorn demo_app.main:app --reload`, then open http://127.0.0.1:8000.
The admin login is `admin` / `demo-admin-pass` and the API key is `demo-admin-key` (demo values; they can be set with the `DEMO_ADMIN_USER`, `DEMO_ADMIN_PASSWORD` and `DEMO_ADMIN_API_KEY` environment variables).

### Allure report

```bash
pytest --alluredir=allure-results
allure serve allure-results            # needs the Allure command line tool
```

In CI, the Allure results, the JUnit report and any failure screenshots are uploaded as build artifacts.

## Design decisions

- **The app lives in the repository.** Tests do not depend on a public site that can change or go down, and the app's data is reset before each test, so every test starts from the same state.
- **Page Object Model.** Pages hold locators and actions and return the next page (`apply.submit()` returns a `ResultPage`); tests hold the asserts.
- **Stable locators.** Every element is found by its `data-test` attribute.
- **Explicit waits only.** Each page object waits until its URL and its main element are there. After a submit that stays on the same page (a form with errors), it waits until the old page is gone, so it never reads the page from before the click.
- **An independent oracle.** The monthly payment is computed again in `tests/data.py` with its own formula, so a bug in the app's calculation cannot pass its own test.
- **Money as `Decimal`.** Prices and payments are compared exactly, never as floats.
- **Parallel by design.** Each pytest-xdist worker starts its own app on its own port, and each UI test opens its own browser.
- **Tests that can fail.** The suite was checked against eleven injected bugs (see above).
- **Checked for flakiness.** Every page object waits until its URL is there and the document has finished loading, and after a submit that stays on the same page it first waits until the old page is gone; without the loading wait, about one run in six read an element of a page that was being replaced. The UI tests were then run 8 times in a row in 4 parallel workers with no failure.
- **Lenient search filters.** On the shop page, a filter value that is not a number is ignored and all cars are shown (the JSON API answers 422 instead).
