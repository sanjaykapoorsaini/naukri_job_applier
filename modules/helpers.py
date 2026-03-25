import os
import re
import sys
import csv
import json
import shutil
import pathlib
import subprocess

from time import sleep
from random import randint, uniform
from datetime import datetime

from config.settings import logs_folder_path, click_gap, smooth_scroll


# ─────────────────────────────────────────────
# Directory helpers
# ─────────────────────────────────────────────

def make_directories(paths: list[str]) -> None:
    for path in paths:
        path = os.path.expanduser(path).replace("//", "/")
        if "." in os.path.basename(path):
            path = os.path.dirname(path)
        if not path:
            continue
        try:
            os.makedirs(path, exist_ok=True)
        except Exception as e:
            print(f'Error creating directory "{path}": {e}')


def get_default_temp_profile() -> str:
    """
    Returns a standalone Chrome profile directory for the bot.
    MUST be outside Chrome's own data directory to avoid singleton lock
    conflicts with any already-running Chrome instance.
    """
    home = pathlib.Path.home()
    if sys.platform.startswith("win"):
        return r"C:\temp\naukri-bot-profile"
    if sys.platform.startswith("linux"):
        return str(home / ".naukri-bot-profile")
    # macOS: use a path in /tmp, NOT inside ~/Library/Application Support/Google/Chrome/
    return "/tmp/naukri-bot-profile"


# ─────────────────────────────────────────────
# Chrome / driver helpers
# ─────────────────────────────────────────────

def get_chrome_binary_and_version() -> tuple[str | None, int | None]:
    candidates: list[str] = []
    if sys.platform == "darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    elif sys.platform.startswith("win"):
        pf    = os.environ.get("ProgramFiles",     r"C:\Program Files")
        pfx86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        candidates = [
            os.path.join(pf,    "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(pfx86, "Google", "Chrome", "Application", "chrome.exe"),
        ]
    else:
        for name in ("google-chrome-stable", "google-chrome", "chromium-browser", "chromium"):
            found = shutil.which(name)
            if found:
                candidates.append(found)

    for binary in candidates:
        if not binary or not os.path.isfile(binary):
            continue
        try:
            out  = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=20)
            text = (out.stdout or "") + (out.stderr or "")
            m    = re.search(r"(?:Google Chrome|Chromium)\s+(\d+)\.", text)
            if not m:
                m = re.search(r"(\d+)\.\d+\.\d+\.\d+", text)
            major = int(m.group(1)) if m else None
            return binary, major
        except (OSError, subprocess.TimeoutExpired, ValueError):
            continue
    return None, None


# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────

def _log_path() -> str:
    return os.path.join(logs_folder_path, f"log_{datetime.now().strftime('%Y%m%d')}.txt")


def print_lg(*args, from_critical: bool = False) -> None:
    parts = [str(a) for a in args]
    msg   = " ".join(parts)
    prefix = "[CRITICAL] " if from_critical else ""
    print(prefix + msg)
    try:
        make_directories([logs_folder_path])
        with open(_log_path(), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} {prefix}{msg}\n")
    except Exception:
        pass


def critical_error_log(reason: str, exc: Exception) -> None:
    print_lg(reason, exc, datetime.now(), from_critical=True)


# ─────────────────────────────────────────────
# CSV history
# ─────────────────────────────────────────────

def save_to_csv(row: dict, file_path: str) -> None:
    make_directories([file_path])
    file_exists = os.path.isfile(file_path)
    try:
        with open(file_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=row.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)
    except Exception as e:
        print_lg(f"Failed to write CSV row: {e}")


def load_applied_job_ids(file_path: str) -> set[str]:
    ids: set[str] = set()
    if not os.path.isfile(file_path):
        return ids
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                jid = row.get("job_id") or row.get("Job ID")
                if jid:
                    ids.add(jid.strip())
    except Exception as e:
        print_lg(f"Failed to read applied history: {e}")
    return ids


# ─────────────────────────────────────────────
# Click / scroll helpers
# ─────────────────────────────────────────────

def random_sleep(min_s: float = 0.5, max_s: float = 1.5) -> None:
    sleep(uniform(min_s, max_s))


def smart_click(driver, element) -> None:
    if click_gap > 0:
        sleep(uniform(0, click_gap))
    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
        sleep(0.3)
        element.click()
    except Exception:
        driver.execute_script("arguments[0].click();", element)


def scroll_to_view(driver, element, smooth: bool | None = None) -> None:
    use_smooth = smooth_scroll if smooth is None else smooth
    behaviour  = "smooth" if use_smooth else "instant"
    try:
        driver.execute_script(
            f"arguments[0].scrollIntoView({{behavior: '{behaviour}', block: 'center'}});",
            element,
        )
        sleep(0.4)
    except Exception:
        pass


def scroll_page(driver, direction: str = "down", amount: int = 500) -> None:
    delta = amount if direction == "down" else -amount
    driver.execute_script(f"window.scrollBy(0, {delta});")
    sleep(0.3)


# ─────────────────────────────────────────────
# Text / number utilities
# ─────────────────────────────────────────────

def salary_to_lakh_str(annual_inr: int) -> str:
    lakh = annual_inr / 100_000
    return f"{lakh:.2f}"


def salary_monthly(annual_inr: int) -> str:
    return str(int(annual_inr / 12))


def notice_days_to_months(days: int) -> str:
    return str(int(days / 30))


def notice_days_to_weeks(days: int) -> str:
    return str(int(days / 7))


def contains_bad_word(text: str, bad_words: list[str]) -> str | None:
    text_lower = text.lower()
    for word in bad_words:
        if word.lower() in text_lower:
            return word
    return None
