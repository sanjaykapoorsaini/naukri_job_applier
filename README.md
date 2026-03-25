# Naukri Auto Job Applier

Automates job applications on [naukri.com](https://www.naukri.com) using Selenium. Searches for jobs matching your criteria, fills application forms (current/expected CTC, notice period, location, resume upload), and records every application to a CSV.

## Project Structure

```
naukri_job_applier/
├── config/
│   ├── personals.py     ← your name, phone, address
│   ├── questions.py     ← CTC, notice period, resume path, summary, etc.
│   ├── search.py        ← search terms, location, filters, bad words
│   ├── secrets.py       ← Naukri email & password
│   └── settings.py      ← Chrome & bot behaviour settings
├── modules/
│   ├── helpers.py       ← logging, CSV, Chrome detection, click utilities
│   └── open_chrome.py   ← Chrome/ChromeDriver launch (stealth or normal)
├── logs/                ← daily log files (auto-created)
├── all excels/          ← applied_jobs.csv, failed_jobs.csv (auto-created)
├── runBot.py            ← entry point
└── README.md
```

## Setup

1. Install dependencies (same Python environment as the LinkedIn bot is fine):

   ```bash
   pip install selenium undetected-chromedriver pyautogui truststore
   ```

2. Edit `config/secrets.py` — add your Naukri email and password.  
   Leave `password = ""` to log in manually (bot waits 60 s).

3. Edit `config/personals.py` — your name, phone, city.

4. Edit `config/questions.py` — resume path, CTC, notice period, summary.

5. Edit `config/search.py` — job titles, location, filters.

6. Run:

   ```bash
   cd naukri_job_applier
   python runBot.py
   ```

## Configuration Quick Reference

| File | Key settings |
|------|-------------|
| `secrets.py` | `username`, `password` |
| `personals.py` | `first_name`, `last_name`, `phone_number`, `current_city` |
| `questions.py` | `default_resume_path`, `desired_salary`, `current_ctc`, `notice_period`, `years_of_experience` |
| `search.py` | `search_terms`, `search_location`, `date_posted`, `work_mode`, `bad_words`, `blacklisted_companies` |
| `settings.py` | `stealth_mode`, `run_in_background`, `max_applications`, `pause_before_submit` |

## How It Works

1. Opens Chrome (stealth mode by default to reduce bot detection).
2. Logs into Naukri with your credentials.
3. For each `search_terms` entry, builds a Naukri search URL and applies sidebar filters.
4. Iterates job cards across pages (up to `max_search_pages`).
5. Skips jobs matching `blacklisted_companies` or `bad_words`.
6. Opens each job in a new tab, finds the Apply button, fills the form, and submits.
7. Saves successful applications to `all excels/applied_jobs.csv` and failures to `all excels/failed_jobs.csv`.
8. On subsequent runs, already-applied job IDs are skipped.

## Notes

- **SSL / ChromeDriver errors on macOS**: the bot injects `truststore` automatically. If it still fails, set `stealth_mode = False` in `config/settings.py`.
- **CAPTCHA / OTP**: Naukri may show a CAPTCHA on login. The bot pauses for 30 s for manual completion.
- **External apply jobs**: jobs that redirect to a company's own career page are skipped automatically.
- **`pause_before_submit = True`**: lets you review the filled form before submission (recommended for first few runs).

## Disclaimer

For educational and personal use only. Use in compliance with Naukri's [Terms of Service](https://www.naukri.com/corporateterms.php).
