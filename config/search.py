####################################################### NAUKRI SEARCH PREFERENCES #######################################################

# Job titles to search for (the bot cycles through all of them)
search_terms = [
    "Site Reliability Engineer",
    "SRE",
    "Senior Site Reliability Engineer",
    "Lead Site Reliability Engineer",
    "Platform Engineer",
    "DevOps Engineer",
    "Senior DevOps Engineer",
    "Cloud Engineer",
    "Infrastructure Engineer",
    "Observability Engineer",
]

# Location to search in (as typed in Naukri's location box)
search_location = "Pune"               # e.g. "Pune", "Bangalore", "Hyderabad", "Remote"

# After how many applications in the current search term should the bot move to the next?
switch_number = 20                     # integer > 0

# Randomise the order of search_terms each run?
randomize_search_order = False         # True or False


# >>>>>>>>>>> JOB FILTERS <<<<<<<<<<<

# Experience filter (years)
min_experience = 10                    # integer, e.g. 10
max_experience = 19                    # integer, e.g. 17

# Salary filter (annual CTC in lakhs, Naukri uses lakh ranges like 15, 20, 25 …)
min_salary_lakh = 50                   # e.g. 50 (means 50 LPA and above). Set 0 to skip.

# Employment type — leave [] to skip the filter
job_type = ["Full Time", "Permanent","Part Time"]  # "Full Time", "Part Time", "Contract", "Temporary", "Fresher"

# Work mode — leave [] to skip
work_mode = ["Hybrid", "Remote", "Work from office"]  # "Work from office", "Remote", "Hybrid"

# Date posted filter
date_posted = "Last 7 days"            # "Last 1 day", "Last 3 days", "Last 7 days", "Last 15 days", "Last 30 days" or "" to skip

# Companies to skip (partial match, case-insensitive)
blacklisted_companies = ["Crossover"]  # e.g. ["Crossover", "HCL", "Infosys BPO"]

# Skip jobs whose description contains these words (case-insensitive)
bad_words = [
    "US Citizen", "USA Citizen", "No C2C",
    ".NET Developer", "PHP", "Ruby on Rails",
    "Embedded", "CNC",
]

# Skip jobs requiring more experience than this (set -1 to apply to all)
current_experience = 17                # integer >= -1

# Pause after filters are applied so you can tweak them in the browser?
pause_after_filters = True             # True or False
