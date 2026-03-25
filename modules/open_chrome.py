import sys

from modules.helpers import (
    critical_error_log,
    get_chrome_binary_and_version,
    get_default_temp_profile,
    make_directories,
    print_lg,
)
from config.settings import (
    run_in_background,
    stealth_mode,
    disable_extensions,
    safe_mode,
    file_name,
    failed_file_name,
    logs_folder_path,
)

# Always import plain selenium so the fallback path works regardless of stealth_mode
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import SessionNotCreatedException

if stealth_mode:
    try:
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass
    import undetected_chromedriver as uc


def _build_options(use_uc: bool = True):
    options = uc.ChromeOptions() if (use_uc and stealth_mode) else Options()
    if run_in_background:
        options.add_argument("--headless=new")
    if disable_extensions:
        options.add_argument("--disable-extensions")
    # Chrome 134+ requires these flags to open a window reliably via automation
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    return options


def createChromeSession(isRetry: bool = False, force_plain: bool = False):
    make_directories([file_name, failed_file_name, logs_folder_path + "/screenshots"])

    use_uc   = stealth_mode and not force_plain
    options  = _build_options(use_uc=use_uc)
    temp_prof = get_default_temp_profile()

    if isRetry:
        print_lg("Retrying with guest profile — browsing history will not be saved.")
        options.add_argument(f"--user-data-dir={temp_prof}")
    elif safe_mode:
        print_lg("Safe mode: using guest profile.")
        options.add_argument(f"--user-data-dir={temp_prof}")
    else:
        print_lg("Using default Chrome profile.")

    if use_uc:
        print_lg("Downloading ChromeDriver (undetected mode)...")
        chrome_bin, version_main = get_chrome_binary_and_version()
        uc_kw: dict = {"headless": False}   # must be explicit for Chrome 134+
        if chrome_bin:
            uc_kw["browser_executable_path"] = chrome_bin
        if version_main is not None:
            uc_kw["version_main"] = version_main
        if chrome_bin:
            print_lg(f"Chrome binary: {chrome_bin}  (major: {version_main or 'unknown'})")
        driver = uc.Chrome(options=options, **uc_kw)
    else:
        plain_opts = Options()
        for arg in options.arguments:
            plain_opts.add_argument(arg)
        driver = webdriver.Chrome(options=plain_opts)

    driver.maximize_window()
    wait    = WebDriverWait(driver, 10)
    actions = ActionChains(driver)
    return options, driver, actions, wait


def _uc_browser_window_not_found(err_s: str) -> bool:
    return "browser window not found" in err_s or "unhandled inspector error" in err_s


try:
    options, driver, actions, wait = None, None, None, None
    options, driver, actions, wait = createChromeSession()
except SessionNotCreatedException as e:
    critical_error_log("SessionNotCreatedException — retrying with guest profile", e)
    options, driver, actions, wait = createChromeSession(True)
except Exception as e:
    err_s = str(e).lower()

    if _uc_browser_window_not_found(err_s) and stealth_mode:
        # Chrome 134+ + undetected-chromedriver 3.5.5 incompatibility.
        # Fall back to plain webdriver automatically.
        print_lg(
            "undetected-chromedriver failed to attach (Chrome 134+ incompatibility).\n"
            "Falling back to plain Selenium WebDriver…"
        )
        try:
            options, driver, actions, wait = createChromeSession(force_plain=True)
        except Exception as e2:
            critical_error_log("Fallback webdriver also failed", e2)
            sys.exit(1)
    else:
        msg = "Failed to open Chrome."
        if "certificate_verify_failed" in err_s or ("ssl" in err_s and "cert" in err_s):
            msg = (
                "SSL certificate error while downloading ChromeDriver.\n"
                "Fix: pip install truststore\n"
                "Or: set stealth_mode = False in config/settings.py"
            )
        elif "cannot connect to chrome" in err_s or "chrome not reachable" in err_s:
            msg = (
                "ChromeDriver could not attach to Chrome.\n"
                "Fix: set stealth_mode = False in config/settings.py"
            )
        print_lg(msg)
        critical_error_log("In createChromeSession", e)
        try:
            import pyautogui
            pyautogui.alert(msg, "Chrome Error")
        except Exception:
            pass
        try:
            driver.quit()
        except Exception:
            pass
        sys.exit(1)
