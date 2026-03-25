####################################################### BOT SETTINGS #######################################################

# >>>>>>>>>>> OUTPUT FILES <<<<<<<<<<<

file_name        = "all excels/applied_jobs.csv"
failed_file_name = "all excels/failed_jobs.csv"
logs_folder_path = "logs/"


# >>>>>>>>>>> CHROME SETTINGS <<<<<<<<<<<

# Show the browser window (False = headless/background)
run_in_background = False           # True or False

# Disable Chrome extensions for better performance
disable_extensions = False          # True or False

# Use safe (guest) profile — avoids conflicts with your daily Chrome profile
safe_mode = True                    # True or False

# Use undetected-chromedriver to bypass bot-detection (needs pip install undetected-chromedriver)
stealth_mode = True                 # True or False


# >>>>>>>>>>> BEHAVIOUR <<<<<<<<<<<

# Maximum gap (seconds) between clicks — randomised between 0 and this value
click_gap = 2                       # integer >= 0

# Keep running continuously until stopped manually?
run_non_stop = False                # True or False

# Keep screen awake while the bot runs?
keep_screen_awake = True            # True or False

# Scroll behaviour: True = smooth, False = instant
smooth_scroll = False               # True or False

# Maximum jobs to apply to per session (set 0 for unlimited)
max_applications = 0                # integer >= 0

# Maximum pages of search results to scan per search term
max_search_pages = 5                # integer >= 1
