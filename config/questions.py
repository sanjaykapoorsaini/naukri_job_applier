####################################################### APPLICATION ANSWERS #######################################################

# Path to your resume PDF to be uploaded
default_resume_path = "/Users/skumar26/sre/Auto_job_applier_linkedIn/UpdatedSanjayKumar.pdf"

# Total years of experience (shown in numeric fields)
years_of_experience = "15"          # e.g. "8", "10", "15"

# Do you need visa sponsorship?
require_visa = "No"                 # "Yes" or "No"

# Portfolio / GitHub
website = "https://github.com/sanjaykapoorsaini"

# LinkedIn profile URL
linkedIn = "https://www.linkedin.com/in/sanjay-kumar-92431936"

# Expected CTC (in INR per year, numbers only)
desired_salary = 9500000            # e.g. 9500000 for 95 LPA — do NOT use quotes
'''
When the Naukri form asks in "lakhs", the bot will convert automatically:
  9500000  →  "95.00"
When asked per month it divides by 12.
'''

# Current CTC (in INR per year)
current_ctc = 9000000               # Do NOT use quotes

# Notice period in days
notice_period = 30                  # 0, 15, 30, 60, 90 — do NOT use quotes

# Professional headline
headline = "Senior Site Reliability Engineer @Broadcom | CKS, CKA, CKAD | 15+ Years | Python, Golang, Kubernetes"

# Professional summary shown in text areas
summary = """
15+ Years of Engineering Excellence | Ex-Google, VMware, Broadcom | SRE Lead
I am a Senior SRE Lead dedicated to the principle that reliability is a software engineering challenge.
With a career spanning 15+ years, I leverage Python, Go, and Kubernetes to build resilient,
high-availability platforms for global enterprises.
"""

# Cover letter text
cover_letter = """
I am excited to apply for this role. With 15+ years of experience in Site Reliability Engineering,
I have consistently built and maintained highly available, scalable systems. I look forward to
contributing to your team.
"""

# Most recent employer name
recent_employer = "Broadcom"

# Confidence level for skill-rating questions (1–10)
confidence_level = "8"


# >>>>>>>>>>> BEHAVIOUR SETTINGS <<<<<<<<<<<

# Pause before every submit to let you review?
pause_before_submit = True          # True or False

# Pause when the bot cannot answer a question?
pause_at_failed_question = True     # True or False

# Overwrite previously saved answers?
overwrite_previous_answers = False  # True or False
