"""Creates the WebDriver for a test. Selenium Manager downloads the matching driver."""
from selenium import webdriver

NO_PASSWORD_POPUPS = {
    "credentials_enable_service": False,
    "profile.password_manager_enabled": False,
    "profile.password_manager_leak_detection": False,
}


def create_driver(browser="chrome", headless=True):
    browser = browser.lower()
    if browser in ("chrome", "edge"):
        options = webdriver.ChromeOptions() if browser == "chrome" else webdriver.EdgeOptions()
        options.add_experimental_option("prefs", NO_PASSWORD_POPUPS)
        options.add_argument("--window-size=1366,900")
        options.add_argument("--disable-dev-shm-usage")
        if headless:
            options.add_argument("--headless=new")
        driver = webdriver.Chrome(options=options) if browser == "chrome" else webdriver.Edge(options=options)
    elif browser == "firefox":
        options = webdriver.FirefoxOptions()
        if headless:
            options.add_argument("-headless")
        driver = webdriver.Firefox(options=options)
        driver.set_window_size(1366, 900)
    else:
        raise ValueError(f"Unsupported browser '{browser}': use chrome, edge or firefox")
    return driver
