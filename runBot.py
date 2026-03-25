"""
Naukri Auto Job Applier
=======================
Automates job applications on naukri.com.

Usage:
    python runBot.py

Configure everything in the config/ folder before running.
"""

import os
import sys
import csv
import time
import random
import hashlib
from datetime import datetime

# Inject macOS / corporate-network SSL trust store before any HTTPS
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    ElementClickInterceptedException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)

from config.personals  import first_name, last_name, phone_number, current_city
from config.questions  import (
    default_resume_path, years_of_experience, require_visa,
    website, linkedIn, desired_salary, current_ctc, notice_period,
    headline, summary, cover_letter, recent_employer, confidence_level,
    pause_before_submit, pause_at_failed_question, overwrite_previous_answers,
)
from config.search import (
    search_terms, search_location, switch_number, randomize_search_order,
    min_experience, max_experience, min_salary_lakh, job_type as job_type_filter,
    work_mode, date_posted, blacklisted_companies, bad_words,
    current_experience, pause_after_filters,
)
from config.secrets  import username, password
from config.settings import (
    file_name, failed_file_name, logs_folder_path,
    run_in_background, run_non_stop, max_applications, max_search_pages,
    click_gap, keep_screen_awake,
)

from modules.open_chrome import driver, wait, actions
from modules.helpers import (
    print_lg, critical_error_log, smart_click, scroll_to_view,
    random_sleep, save_to_csv, load_applied_job_ids,
    salary_to_lakh_str, salary_monthly, notice_days_to_months,
    notice_days_to_weeks, contains_bad_word,
)


# ─────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────

NAUKRI_HOME   = "https://www.naukri.com"
NAUKRI_LOGIN  = "https://www.naukri.com/nlogin/login"
NAUKRI_SEARCH = "https://www.naukri.com/jobs-in-india"

DATE_FILTER_MAP = {
    "Last 1 day":   "1",
    "Last 3 days":  "3",
    "Last 7 days":  "7",
    "Last 15 days": "15",
    "Last 30 days": "30",
}

JOB_TYPE_MAP = {
    "Full Time":   "1",
    "Part Time":   "2",
    "Contract":    "3",
    "Temporary":   "4",
    "Fresher":     "5",
    "Permanent":   "1",
}

applied_job_ids: set[str] = load_applied_job_ids(file_name)
easy_applied_count = 0
failed_count       = 0
skip_count         = 0


# ─────────────────────────────────────────────────────
# Utility wrappers
# ─────────────────────────────────────────────────────

def try_find(by: str, value: str, timeout: float = 5, parent=None):
    context = parent or driver
    try:
        return WebDriverWait(context, timeout).until(
            EC.presence_of_element_located((by, value))
        )
    except (TimeoutException, NoSuchElementException):
        return None


def try_find_all(by: str, value: str, timeout: float = 5, parent=None) -> list:
    context = parent or driver
    try:
        WebDriverWait(context, timeout).until(
            EC.presence_of_element_located((by, value))
        )
        return context.find_elements(by, value)
    except (TimeoutException, NoSuchElementException):
        return []


def try_click(by: str, value: str, timeout: float = 5) -> bool:
    el = try_find(by, value, timeout)
    if el:
        smart_click(driver, el)
        return True
    return False


def safe_send_keys(element, text: str) -> None:
    try:
        element.clear()
        element.send_keys(text)
    except Exception:
        driver.execute_script("arguments[0].value = arguments[1];", element, text)


def current_url() -> str:
    try:
        return driver.current_url
    except Exception:
        return ""


# ─────────────────────────────────────────────────────
# Login
# ─────────────────────────────────────────────────────

def is_logged_in() -> bool:
    try:
        # Naukri shows user avatar / name in navbar when logged in
        driver.find_element(By.CSS_SELECTOR, "div.nI-gNb-drawer__icon, a.nI-gNb-icns__userAvtar, .naukri-brand-app-title")
        return "nlogin" not in current_url()
    except NoSuchElementException:
        return False


def login() -> bool:
    print_lg("Navigating to Naukri login page…")
    driver.get(NAUKRI_LOGIN)
    random_sleep(2, 3)

    if is_logged_in():
        print_lg("Already logged in.")
        return True

    if not username or not password:
        print_lg("No credentials set — waiting 60 s for manual login…")
        time.sleep(60)
        return is_logged_in()

    # Email
    email_field = try_find(By.CSS_SELECTOR, "input#usernameField, input[placeholder*='email' i], input[name='username']", 10)
    if not email_field:
        print_lg("Could not find email field on login page.")
        return False
    safe_send_keys(email_field, username)
    random_sleep(0.5, 1)

    # Password
    pwd_field = try_find(By.CSS_SELECTOR, "input#passwordField, input[type='password']", 5)
    if not pwd_field:
        print_lg("Could not find password field.")
        return False
    safe_send_keys(pwd_field, password)
    random_sleep(0.5, 1)

    # Submit
    submit = try_find(By.CSS_SELECTOR, "button[type='submit'].loginButton, button.btn-secondary, button[type='submit']", 5)
    if submit:
        smart_click(driver, submit)
    else:
        pwd_field.send_keys(Keys.RETURN)

    random_sleep(3, 5)

    if is_logged_in():
        print_lg("Login successful.")
        return True

    # Naukri sometimes shows a CAPTCHA or 2-FA — give user time
    print_lg("Auto-login may have been blocked. Waiting 30 s for manual completion…")
    time.sleep(30)
    return is_logged_in()


# ─────────────────────────────────────────────────────
# Search & Filters
# ─────────────────────────────────────────────────────

def build_search_url(term: str) -> str:
    """
    Builds the Naukri search URL.
    Location goes as ?l= query param — this is the format that Naukri uses
    to redirect to the TopTier interface (confirmed by live URL observation).
    """
    slug = term.lower().replace(" ", "-")
    url  = f"{NAUKRI_HOME}/{slug}-jobs"
    params = []
    if search_location:
        params.append(f"l={search_location.strip().lower().replace(' ', '-')}")
    if min_experience or max_experience:
        params.append(f"experience={min_experience}-{max_experience}")
    if params:
        url += "?" + "&".join(params)
    return url


def apply_filters_via_ui() -> None:
    """
    Applies sidebar filters after the search results page has loaded.
    Naukri's filter panel uses checkboxes with data attributes.
    """
    random_sleep(2, 4)

    # ── Date posted ──
    if date_posted and date_posted in DATE_FILTER_MAP:
        days_val = DATE_FILTER_MAP[date_posted]
        label_xpath = f"//label[contains(@for,'freshness') and .//input[@value='{days_val}']]"
        el = try_find(By.XPATH, label_xpath, 3)
        if el:
            smart_click(driver, el)
            random_sleep(1, 2)

    # ── Job type ──
    for jt in job_type_filter:
        code = JOB_TYPE_MAP.get(jt)
        if code:
            el = try_find(By.XPATH, f"//label[contains(@for,'jobType') and .//input[@value='{code}']]", 2)
            if el:
                smart_click(driver, el)
                random_sleep(0.5, 1)

    # ── Work mode (Naukri calls it "Work Type") ──
    mode_map = {"Remote": "5", "Hybrid": "6", "Work from office": "1"}
    for mode in work_mode:
        code = mode_map.get(mode)
        if code:
            el = try_find(By.XPATH, f"//label[.//input[@name='workFromHome' and @value='{code}']]", 2)
            if el:
                smart_click(driver, el)
                random_sleep(0.5, 1)

    random_sleep(1, 2)

    if pause_after_filters:
        input("\n[PAUSED] Adjust filters in the browser if needed, then press ENTER to continue…\n")


# ─────────────────────────────────────────────────────
# Job card parsing
# ─────────────────────────────────────────────────────

def _dom_walk_up(js_selector: str, min_h: int = 80, min_w: int = 300, max_depth: int = 10) -> list:
    """
    For each element matching js_selector, walks up the DOM to find a
    card-sized container.  Uses offsetHeight/Width (works off-screen).
    """
    try:
        return driver.execute_script(f"""
            const seen = new Set(), cards = [];
            for (const root of document.querySelectorAll({js_selector!r})) {{
                let el = root;
                for (let i = 0; i < {max_depth}; i++) {{
                    if (!el.parentElement) break;
                    el = el.parentElement;
                    if (el.offsetHeight >= {min_h} && el.offsetWidth >= {min_w}) {{
                        if (!seen.has(el)) {{ seen.add(el); cards.push(el); }}
                        break;
                    }}
                }}
            }}
            return cards;
        """) or []
    except Exception as e:
        print_lg(f"  [debug] DOM walk error ({js_selector}): {e}")
        return []


def get_job_cards() -> list:
    """
    Return job-card elements from the current search-results page.

    Strategy (in order):
    1. Wait up to 25 s for job-detail links.  TopTier uses href="/job-listings-{slug}"
       (hyphen, one URL segment); classic SRP uses href="/job-listings/{slug}" (slash).
       Both are matched by a[href*='job-listings'].
    2. Walk up from "Apply / Quick apply" buttons (TopTier uses JS routing,
       no href links — but every card has a visible Apply button).
    3. Find the largest group of repeated sibling elements (generic fallback).
    4. Classic CSS selectors for legacy Naukri SRP.
    5. Dump diagnostics and give up.
    """
    # ── 1. Link-based detection (classic SRP) ───────────────────────────────
    # Match both /job-listings/{slug} (classic) and /job-listings-{slug} (TopTier)
    job_links = try_find_all(By.CSS_SELECTOR, "a[href*='job-listings']", timeout=20)
    if job_links:
        print_lg(f"  [debug] {len(job_links)} job-detail link(s) found — walking to containers…")
        cards = _dom_walk_up('a[href*="job-listings"]')
        if cards:
            print_lg(f"  [debug] link-walk: {len(cards)} card(s).")
            return cards
        print_lg(f"  [debug] link-walk failed; using raw anchors.")
        return job_links

    # ── 2. Apply-button detection (TopTier / Naukri CSR) ─────────────────────
    # Every TopTier job card has a "Quick apply" or "Apply" button.
    # Wait up to 20 s for any of them to appear.
    print_lg("  [debug] No job-detail links found. Waiting for Apply buttons (up to 20 s)…")
    apply_btn_sel = (
        "button.apply-button, a.apply-button, "
        "button[class*='apply' i], a[class*='apply' i], "
        "span[class*='apply' i]"
    )
    apply_btns = try_find_all(By.CSS_SELECTOR, apply_btn_sel, timeout=5)
    if not apply_btns:
        # Fall back to text-content search via JS
        try:
            apply_btns = driver.execute_script("""
                const texts = ['quick apply','apply now','apply','easy apply'];
                return [...document.querySelectorAll('button,a,span')]
                    .filter(el => texts.includes((el.textContent||'').trim().toLowerCase())
                                  && el.offsetWidth > 0);
            """) or []
        except Exception:
            apply_btns = []

    if apply_btns:
        print_lg(f"  [debug] {len(apply_btns)} Apply button(s) found — walking to card containers…")
        try:
            cards = driver.execute_script("""
                const texts = ['quick apply','apply now','apply','easy apply'];
                const btns = [...document.querySelectorAll('button,a,span')]
                    .filter(el => texts.includes((el.textContent||'').trim().toLowerCase())
                                  && el.offsetWidth > 0);
                const seen = new Set(), cards = [];
                for (const btn of btns) {
                    let el = btn;
                    for (let i = 0; i < 12; i++) {
                        if (!el.parentElement) break;
                        el = el.parentElement;
                        if (el.offsetHeight >= 80 && el.offsetWidth >= 300) {
                            if (!seen.has(el)) { seen.add(el); cards.push(el); }
                            break;
                        }
                    }
                }
                return cards;
            """) or []
        except Exception as e:
            print_lg(f"  [debug] Apply-walk error: {e}")
            cards = []
        if cards:
            print_lg(f"  [debug] Apply-walk: {len(cards)} card(s).")
            return cards

    # ── 3. Repeated-sibling heuristic (any layout) ───────────────────────────
    print_lg("  [debug] Trying repeated-sibling heuristic…")
    try:
        cards = driver.execute_script("""
            const groups = new Map();
            for (const el of document.querySelectorAll('div,article,li,section')) {
                const p = el.parentElement;
                if (!p) continue;
                const same = [...p.children].filter(c => c.tagName === el.tagName);
                if (same.length >= 3) {
                    if (!groups.has(p)) groups.set(p, same);
                }
            }
            let best = [], bestScore = 0;
            for (const [, grp] of groups) {
                const s = grp[0];
                if (s.offsetHeight < 80 || s.offsetWidth < 300) continue;
                if (grp.length > bestScore) { bestScore = grp.length; best = grp; }
            }
            return best;
        """) or []
        if cards:
            print_lg(f"  [debug] sibling-heuristic: {len(cards)} card(s).")
            return cards
    except Exception as e:
        print_lg(f"  [debug] sibling-heuristic error: {e}")

    # ── 4. Classic CSS selectors ──────────────────────────────────────────────
    selectors = [
        "div.cust-job-tuple", "article.jobTuple", "div.srp-jobtuple-wrapper",
        "div.job-tuple-wrapper", "li.jobTuple", "[data-job-id]", "[data-jobid]",
        "article[class*='jobTuple']", "div[class*='jobTuple']", "li[class*='jobTuple']",
        "div[class*='job-tuple']", "div[class*='JobTuple']", "div[class*='tuple-wrapper']",
        "div[class*='jobCard']", "div[class*='job-card']", "article",
    ]
    for sel in selectors:
        cards = try_find_all(By.CSS_SELECTOR, sel, timeout=3)
        if cards:
            print_lg(f"  [debug] CSS selector {sel!r}: {len(cards)} card(s).")
            return cards

    # ── 5. Diagnostics ────────────────────────────────────────────────────────
    print_lg(f"  [debug] No cards found on: {current_url()}")
    try:
        hrefs = driver.execute_script("""
            return [...new Set(
                [...document.querySelectorAll('a[href]')]
                    .map(a => a.getAttribute('href'))
                    .filter(h => h && !h.startsWith('javascript') && !h.startsWith('#'))
            )].slice(0, 15);
        """) or []
        print_lg(f"  [debug] Anchor hrefs on page: {hrefs}")
    except Exception:
        pass
    try:
        btns = driver.execute_script("""
            return [...new Set(
                [...document.querySelectorAll('button,a')]
                    .map(el => (el.textContent||'').trim())
                    .filter(t => t.length > 0 && t.length < 40)
            )].slice(0, 15);
        """) or []
        print_lg(f"  [debug] Button/link texts on page: {btns}")
    except Exception:
        pass
    return []


def extract_job_id(card) -> str:
    try:
        # 1. Explicit data attributes (classic SRP)
        job_id = card.get_attribute("data-job-id") or card.get_attribute("data-jobid") or ""
        if job_id:
            return job_id.strip()

        # 2. Parse numeric ID from /job-listings/ URL slug
        link_el = None
        if card.tag_name.lower() == "a":
            link_el = card
        else:
            try:
                link_el = card.find_element(By.CSS_SELECTOR, "a[href*='job-listings']")
            except Exception:
                pass
        if link_el:
            href = link_el.get_attribute("href") or ""
            # TopTier:  /job-listings-{slug}   e.g. …-060326031076
            # Classic:  /job-listings/{slug}   e.g. …--1234567890
            if "job-listings" in href:
                # Extract the last numeric run (≥8 digits) — that's the job ID
                import re as _re
                nums = _re.findall(r'\d{8,}', href)
                if nums:
                    return nums[-1]
                # Fallback: last path segment up to 64 chars
                slug = href.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
                if slug:
                    return slug[:64]

        # 3. HTML id attribute
        html_id = card.get_attribute("id") or ""
        if html_id:
            return html_id

        # 4. TopTier fallback: stable hash of card text content
        #    Prevents re-applying to the same job across runs.
        text = (card.text or "").strip()
        if text:
            return "tt_" + hashlib.md5(text[:300].encode("utf-8", errors="ignore")).hexdigest()[:16]

        return ""
    except Exception:
        return ""


def extract_job_info(card) -> dict:
    def safe_text(sel: str, parent=None) -> str:
        try:
            el = (parent or card).find_element(By.CSS_SELECTOR, sel)
            return el.text.strip()
        except Exception:
            return ""

    def safe_attr(sel: str, attr: str, parent=None) -> str:
        try:
            el = (parent or card).find_element(By.CSS_SELECTOR, sel)
            return (el.get_attribute(attr) or "").strip()
        except Exception:
            return ""

    title   = (
        safe_text("a.title, a.jobTitle, .title-link, a[class*='title'], .row1 a")
        or safe_text("a[href*='job-listings']")
    )
    company = safe_text(
        "a.subTitle, .companyInfo a, .comp-name, a[class*='comp'], .comp-info a, "
        "[class*='companyName'], [class*='company-name'], [class*='comp-name']"
    )
    exp     = safe_text(
        ".exp, .exp-wrap, span[title*='xperience'], li.experience, .expwdth, "
        "[class*='experience'], [class*='exp-']"
    )
    salary  = safe_text(
        ".sal, .salary-wrap, span[title*='alary'], span[title*='TC'], li.salary, "
        ".sal-wrap, [class*='salary'], [class*='ctc']"
    )
    loc     = safe_text(
        ".loc, .location-link, span[title*='ocation'], li.location, .loc-wrap, "
        ".locWdth, [class*='location'], [class*='loc-']"
    )
    desc    = safe_text(
        ".job-desc, .jobDesc, .desc-container, .job-description, .jd-desc, "
        "[class*='job-desc'], [class*='jobDesc'], [class*='description']"
    )
    link    = (
        safe_attr("a.title, a.jobTitle, a[class*='title'], .row1 a", "href")
        or safe_attr("a[href*='job-listings']", "href")
    )

    # ── TopTier fallback: parse card's raw text lines ──────────────────────
    # TopTier uses Tailwind hash class names; none of the CSS selectors above
    # will match.  The card's .text property gives us all visible text in DOM
    # order.  A typical TopTier card looks like:
    #   Line 0: job title          (e.g. "Senior SRE II")
    #   Line 1: company name       (e.g. "McKinsey & Company")
    #   Line 2: industry / size    (e.g. "Management Consulting · 100001+ employees")
    #   Line 3+: location, salary, skills, exp, button text
    if not title or not company:
        lines = [l.strip() for l in (card.text or "").splitlines()
                 if l.strip() and len(l.strip()) > 2]
        # Filter out button labels and very short tokens
        skip_tokens = {"apply", "quick apply", "apply now", "easy apply",
                       "on site", "remote", "hybrid", "save", "not disclosed"}
        content_lines = [l for l in lines if l.lower() not in skip_tokens]
        if not title and content_lines:
            title = content_lines[0][:120]
        if not company and len(content_lines) > 1:
            company = content_lines[1][:80]

    return {
        "title":   title,
        "company": company,
        "exp":     exp,
        "salary":  salary,
        "location": loc,
        "description": desc,
        "link":    link,
    }


# ─────────────────────────────────────────────────────
# Job relevance checks
# ─────────────────────────────────────────────────────

def should_skip_job(info: dict, job_id: str) -> str | None:
    if job_id and job_id in applied_job_ids:
        return "already applied"

    company_lower = info["company"].lower()
    for bc in blacklisted_companies:
        if bc.lower() in company_lower:
            return f"blacklisted company: {bc}"

    text = f"{info['title']} {info['description']}".lower()
    hit  = contains_bad_word(text, bad_words)
    if hit:
        return f"bad word: {hit}"

    return None


# ─────────────────────────────────────────────────────
# Application form helpers
# ─────────────────────────────────────────────────────

def upload_resume(form_context=None) -> bool:
    if not default_resume_path or not os.path.isfile(default_resume_path):
        return False
    ctx = form_context or driver
    inputs = ctx.find_elements(By.CSS_SELECTOR, "input[type='file']")
    for inp in inputs:
        try:
            inp.send_keys(os.path.abspath(default_resume_path))
            random_sleep(1, 2)
            print_lg("Resume uploaded.")
            return True
        except Exception:
            continue
    return False


def fill_text_field(element, value: str) -> None:
    try:
        element.clear()
        random_sleep(0.1, 0.3)
        element.send_keys(value)
    except Exception:
        driver.execute_script("arguments[0].value = arguments[1];", element, value)


def answer_salary_field(element, label_text: str) -> None:
    label_lower = label_text.lower()
    if "lakh" in label_lower:
        fill_text_field(element, salary_to_lakh_str(desired_salary))
    elif "month" in label_lower:
        fill_text_field(element, salary_monthly(desired_salary))
    else:
        fill_text_field(element, str(desired_salary))


def answer_ctc_field(element, label_text: str) -> None:
    label_lower = label_text.lower()
    if "lakh" in label_lower:
        fill_text_field(element, salary_to_lakh_str(current_ctc))
    elif "month" in label_lower:
        fill_text_field(element, salary_monthly(current_ctc))
    else:
        fill_text_field(element, str(current_ctc))


def answer_notice_field(element, label_text: str) -> None:
    label_lower = label_text.lower()
    if "month" in label_lower:
        fill_text_field(element, notice_days_to_months(notice_period))
    elif "week" in label_lower:
        fill_text_field(element, notice_days_to_weeks(notice_period))
    else:
        fill_text_field(element, str(notice_period))


def handle_form_field(label_text: str, element, input_type: str) -> bool:
    label_lower = label_text.lower()

    # ── Dropdowns ──
    if input_type == "select":
        try:
            sel = Select(element)
            opts = [o.text.lower() for o in sel.options]

            if any(k in label_lower for k in ("notice", "joining")):
                # pick best matching option or closest days
                for o in sel.options:
                    t = o.text.lower()
                    if str(notice_period) in t or "immediate" in t:
                        sel.select_by_visible_text(o.text)
                        return True
                sel.select_by_index(1)
                return True

            if any(k in label_lower for k in ("current ctc", "current salary", "ctc")):
                lakh_val = int(float(salary_to_lakh_str(current_ctc)))
                for o in sel.options:
                    if str(lakh_val) in o.text or str(lakh_val - 1) in o.text:
                        sel.select_by_visible_text(o.text)
                        return True
                sel.select_by_index(1)
                return True

            if any(k in label_lower for k in ("expected", "desired")):
                lakh_val = int(float(salary_to_lakh_str(desired_salary)))
                for o in sel.options:
                    if str(lakh_val) in o.text:
                        sel.select_by_visible_text(o.text)
                        return True
                sel.select_by_index(1)
                return True

            if "experience" in label_lower:
                for o in sel.options:
                    if str(current_experience) in o.text:
                        sel.select_by_visible_text(o.text)
                        return True
                sel.select_by_index(1)
                return True

        except Exception as e:
            print_lg(f"Select field error '{label_text}': {e}")
            return False

    # ── Text / number inputs ──
    if input_type in ("text", "number", "tel"):
        if any(k in label_lower for k in ("expected ctc", "expected salary", "expected compensation")):
            answer_salary_field(element, label_text)
            return True
        if any(k in label_lower for k in ("current ctc", "current salary")):
            answer_ctc_field(element, label_text)
            return True
        if "notice" in label_lower:
            answer_notice_field(element, label_text)
            return True
        if "experience" in label_lower:
            fill_text_field(element, years_of_experience)
            return True
        if any(k in label_lower for k in ("phone", "mobile", "contact")):
            fill_text_field(element, phone_number)
            return True
        if any(k in label_lower for k in ("city", "location", "where")):
            fill_text_field(element, current_city)
            return True
        if any(k in label_lower for k in ("first name", "firstname")):
            fill_text_field(element, first_name)
            return True
        if any(k in label_lower for k in ("last name", "lastname", "surname")):
            fill_text_field(element, last_name)
            return True
        if any(k in label_lower for k in ("linkedin", "linked in")):
            fill_text_field(element, linkedIn)
            return True
        if any(k in label_lower for k in ("website", "portfolio", "github")):
            fill_text_field(element, website)
            return True

    # ── Textareas ──
    if input_type == "textarea":
        if "cover" in label_lower:
            fill_text_field(element, cover_letter)
            return True
        if any(k in label_lower for k in ("summary", "profile", "about")):
            fill_text_field(element, summary)
            return True

    return False


def _label_for_input(inp) -> str:
    """
    Return the human-readable label text for a form input element.
    Tries (in order): <label for="id">, parent <label>, aria-label,
    placeholder, and nearby preceding sibling text.
    """
    try:
        inp_id = inp.get_attribute("id") or ""
        if inp_id:
            try:
                lbl = driver.find_element(By.CSS_SELECTOR, f"label[for='{inp_id}']")
                text = lbl.text.strip()
                if text:
                    return text
            except Exception:
                pass
        # Parent label
        try:
            lbl = inp.find_element(By.XPATH, "ancestor::label[1]")
            text = lbl.text.strip()
            if text:
                return text
        except Exception:
            pass
        # aria-label / aria-labelledby
        aria = inp.get_attribute("aria-label") or ""
        if aria.strip():
            return aria.strip()
        aria_id = inp.get_attribute("aria-labelledby") or ""
        if aria_id:
            try:
                lbl_el = driver.find_element(By.ID, aria_id)
                text = lbl_el.text.strip()
                if text:
                    return text
            except Exception:
                pass
        # placeholder
        ph = inp.get_attribute("placeholder") or ""
        if ph.strip():
            return ph.strip()
    except Exception:
        pass
    return ""


def fill_application_form() -> bool:
    """
    Iterates over all visible form inputs/selects/textareas and fills them.
    Works for both classic Naukri (label+input pairs) and TopTier CSR forms
    (which use aria-label / placeholder instead of <label> elements).
    """
    try:
        upload_resume()

        # Collect all visible interactive elements
        inputs = driver.find_elements(
            By.CSS_SELECTOR,
            "input:not([type='hidden']):not([type='file']):not([type='submit']),"
            "select, textarea"
        )
        for inp in inputs:
            try:
                if not inp.is_displayed() or not inp.is_enabled():
                    continue
                label_text = _label_for_input(inp)
                if not label_text:
                    continue

                tag        = inp.tag_name.lower()
                input_type = inp.get_attribute("type") or tag
                if tag == "select":
                    input_type = "select"
                elif tag == "textarea":
                    input_type = "textarea"

                handle_form_field(label_text, inp, input_type)
                random_sleep(0.2, 0.5)

            except (NoSuchElementException, StaleElementReferenceException):
                continue
            except Exception as e:
                print_lg(f"Error filling field: {e}")
                continue

        return True

    except Exception as e:
        print_lg(f"Error in fill_application_form: {e}")
        return False


# ─────────────────────────────────────────────────────
# Apply to a single job
# ─────────────────────────────────────────────────────

def apply_to_job(card) -> str:
    """
    Returns "applied", "skipped:<reason>", "failed:<reason>", or "external".
    """
    global easy_applied_count, failed_count, skip_count

    job_id = extract_job_id(card)
    info   = extract_job_info(card)

    reason = should_skip_job(info, job_id)
    if reason:
        skip_count += 1
        print_lg(f"  SKIP  [{info['title']} @ {info['company']}] — {reason}")
        return f"skipped:{reason}"

    print_lg(f"  Applying → {info['title']} @ {info['company']} (id: {job_id})")

    # ── Open job detail ───────────────────────────────────────────────────────
    link = info.get("link")
    original_tab  = None
    apply_clicked = False   # True once the Apply/Quick-Apply button has been clicked

    _apply_texts = {"quick apply", "apply now", "apply", "easy apply"}

    def _find_apply_btn_by_text(timeout: float = 5):
        """Find Apply/Quick-Apply button anywhere on the current page by text."""
        for text in ("Quick Apply", "Apply Now", "Easy Apply", "Apply"):
            btn = try_find(By.XPATH,
                f"//button[normalize-space(translate(., 'abcdefghijklmnopqrstuvwxyz',"
                f"'ABCDEFGHIJKLMNOPQRSTUVWXYZ'))='{text.upper()}']", timeout)
            if btn and btn.is_displayed():
                return btn
        # Broader: any button whose text contains "apply"
        btn = try_find(By.XPATH,
            "//button[contains(translate(normalize-space(.),"
            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'apply')]",
            timeout)
        return btn if btn and btn.is_displayed() else None

    if link:
        # Classic SRP: open job detail in a new tab
        original_tab = driver.current_window_handle
        driver.execute_script("window.open(arguments[0], '_blank');", link)
        driver.switch_to.window(driver.window_handles[-1])
        random_sleep(3, 5)   # wait for TopTier CSR page to hydrate
    else:
        # Try standard title-link selectors
        navigated = False
        for title_sel in ["a.title", "a.jobTitle", "a[class*='title']",
                          "h1 a", "h2 a", "h3 a", f"a[href*='job-listings']"]:
            try:
                el = card.find_element(By.CSS_SELECTOR, title_sel)
                url_before = current_url()
                smart_click(driver, el)
                random_sleep(3, 5)
                if current_url() != url_before:
                    navigated = True
                    break
            except Exception:
                continue

        if not navigated:
            # TopTier: click the in-card Apply button.
            # If it's an <a href="job-listings-…"> it navigates; if it's a <button>
            # it opens a modal on the same page.
            btn_in_card = None
            for el in card.find_elements(By.CSS_SELECTOR, "button, a, span"):
                if (el.text or "").strip().lower() in _apply_texts and el.is_displayed():
                    btn_in_card = el
                    break
            if not btn_in_card:
                skip_count += 1
                return "skipped:no link or apply button in card"

            url_before = current_url()
            smart_click(driver, btn_in_card)
            random_sleep(3, 5)

            if current_url() == url_before:
                # Modal opened on the same page — Apply is already clicked
                apply_clicked = True
            # else: navigated to job detail page; fall through to find Apply there

    try:
        # ── On the job detail page: wait for CSR, then find & click Apply ────
        if not apply_clicked:
            # TopTier detail page is CSR — wait up to 15 s for the Apply button
            apply_btn = None
            for attempt in range(3):
                apply_btn = _find_apply_btn_by_text(timeout=5)
                if apply_btn:
                    break
                random_sleep(2, 3)

            # Also try CSS class selectors for classic SRP
            if not apply_btn:
                for sel in [
                    "button.apply-button", "a.apply-button",
                    "button[id*='apply']", "a[id*='apply']",
                    "button.btn-apply", "div.apply-button-container button",
                    "button[data-ga-track*='apply' i]",
                ]:
                    apply_btn = try_find(By.CSS_SELECTOR, sel, timeout=3)
                    if apply_btn:
                        break

            if not apply_btn:
                failed_count += 1
                print_lg("  No Apply button found on detail page.")
                return "failed:no_apply_button"

            btn_text = (apply_btn.text or "").lower()
            if "external" in btn_text or "apply on company" in btn_text:
                print_lg("  External application — skipping.")
                skip_count += 1
                return "external"

            print_lg(f"  Clicking Apply: '{apply_btn.text.strip()}'")
            smart_click(driver, apply_btn)
            random_sleep(2, 4)

        # A modal or new page may appear with a form
        # Look for a submit/next button in the form flow
        max_steps = 5
        for step in range(max_steps):
            # Fill any visible fields
            fill_application_form()
            random_sleep(1, 2)

            # Is there a "Submit" button?
            submit_btn = None
            for sel in [
                "button[type='submit']",
                "button.submit-btn",
                "button.chatbot_submitSend",
                "button[id*='submit' i]",
            ]:
                submit_btn = try_find(By.CSS_SELECTOR, sel, timeout=2)
                if submit_btn and submit_btn.is_displayed():
                    break
            if not submit_btn:
                submit_btn = try_find(By.XPATH,
                    "//button[contains(translate(normalize-space(.),"
                    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'submit')]",
                    timeout=2)
                if submit_btn and not submit_btn.is_displayed():
                    submit_btn = None

            # Or a "Next" / "Continue" button to advance multi-step form?
            next_btn = None
            for label in ("Next", "Continue", "Proceed", "Save & Continue", "Save and Continue"):
                next_btn = try_find(By.XPATH, f"//button[normalize-space()='{label}']", timeout=2)
                if next_btn and next_btn.is_displayed():
                    break
            if not next_btn:
                next_btn = try_find(By.XPATH,
                    "//button[contains(translate(normalize-space(.),"
                    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'continue') or "
                    "contains(translate(normalize-space(.),"
                    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'next')]",
                    timeout=2)
                if next_btn and not next_btn.is_displayed():
                    next_btn = None

            if submit_btn and submit_btn.is_displayed():
                if pause_before_submit:
                    input(f"\n[PAUSED] Review form for '{info['title']}' then press ENTER to submit…\n")
                smart_click(driver, submit_btn)
                random_sleep(2, 3)

                # Confirmation check (covers classic SRP + TopTier modal messages)
                confirm_texts = [
                    "successfully applied", "application submitted",
                    "thank you for applying", "application sent",
                    "you have applied", "applied successfully",
                    "your application has been", "applied!",
                ]
                page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
                if any(t in page_text for t in confirm_texts):
                    easy_applied_count += 1
                    applied_job_ids.add(job_id)
                    print_lg(f"  Applied! Total: {easy_applied_count}")
                    save_to_csv({
                        "job_id":      job_id,
                        "title":       info["title"],
                        "company":     info["company"],
                        "location":    info["location"],
                        "salary":      info["salary"],
                        "applied_at":  datetime.now().isoformat(),
                        "link":        info["link"],
                    }, file_name)
                    return "applied"
                else:
                    print_lg("  Submit clicked but no confirmation found.")
                    break

            elif next_btn and next_btn.is_displayed():
                smart_click(driver, next_btn)
                random_sleep(1.5, 2.5)
            else:
                # Nothing to click — maybe already done or needs manual input
                if pause_at_failed_question:
                    input(f"\n[PAUSED] Unknown form state for '{info['title']}'. Handle manually then press ENTER…\n")
                break

        # If we reach here without confirmed apply, count as failed
        failed_count += 1
        save_to_csv({
            "job_id":   job_id,
            "title":    info["title"],
            "company":  info["company"],
            "reason":   "form not completed",
            "link":     info["link"],
            "failed_at": datetime.now().isoformat(),
        }, failed_file_name)
        return "failed:form_incomplete"

    finally:
        # Close newly opened tab and return to listing
        if link and original_tab:
            try:
                driver.close()
                driver.switch_to.window(original_tab)
            except Exception:
                pass
        random_sleep(1, 2)


# ─────────────────────────────────────────────────────
# Search page iteration
# ─────────────────────────────────────────────────────

def process_search_term(term: str) -> int:
    print_lg(f"\n{'='*60}")
    print_lg(f"Search: '{term}'  |  Location: '{search_location}'")
    print_lg(f"{'='*60}")

    url = build_search_url(term)
    driver.get(url)
    # TopTier is a Next.js CSR app — give it extra time to bootstrap React
    # and fire its initial data fetch before we try to interact with filters.
    random_sleep(5, 8)

    apply_filters_via_ui()

    apps_this_term = 0

    for page_num in range(1, max_search_pages + 1):
        print_lg(f"  Page {page_num} …")
        random_sleep(1, 2)

        cards = get_job_cards()
        if not cards:
            print_lg("  No job cards found on this page.")
            break

        print_lg(f"  Found {len(cards)} job(s) on page {page_num}.")

        for idx, card in enumerate(cards):
            if max_applications > 0 and easy_applied_count >= max_applications:
                print_lg(f"  Reached max_applications ({max_applications}). Stopping.")
                return apps_this_term

            result = apply_to_job(card)

            if result == "applied":
                apps_this_term += 1

            if apps_this_term >= switch_number:
                print_lg(f"  Reached switch_number ({switch_number}) for this term.")
                return apps_this_term

        # Go to next page
        next_page = try_find(By.CSS_SELECTOR, "a[data-ga-track*='next' i], a.fright.fs14.pagination-btn", timeout=3)
        if not next_page:
            # Try numbered pagination
            next_page = try_find(By.XPATH, f"//a[contains(@class,'pagination') and text()='{page_num + 1}']", timeout=3)
        if next_page:
            smart_click(driver, next_page)
            random_sleep(2, 4)
        else:
            print_lg("  No next page found.")
            break

    return apps_this_term


# ─────────────────────────────────────────────────────
# Main loop
# ─────────────────────────────────────────────────────

def run() -> None:
    global easy_applied_count, failed_count, skip_count

    print_lg("\n" + "="*60)
    print_lg("  Naukri Auto Job Applier")
    print_lg("="*60)

    if not login():
        print_lg("Login failed. Exiting.")
        return

    terms = search_terms.copy()
    if randomize_search_order:
        random.shuffle(terms)

    while True:
        for term in terms:
            process_search_term(term)

        print_lg(f"\n── Session summary ──")
        print_lg(f"Applied : {easy_applied_count}")
        print_lg(f"Skipped : {skip_count}")
        print_lg(f"Failed  : {failed_count}")

        if not run_non_stop:
            break

        print_lg("\nRun non-stop is ON — restarting after 60 s…")
        time.sleep(60)

    print_lg("\nBot finished.")


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print_lg("\nInterrupted by user.")
    finally:
        try:
            driver.quit()
        except Exception:
            pass
