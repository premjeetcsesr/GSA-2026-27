# 🚀 Google Student Ambassador (GSA 2026-27) — Form & Certificate Automation Suite

A clean, config-driven Playwright & Pillow automation suite for **Google Student Ambassador (GSA)** workflows — organized into three completely independent modules: **`Product-Trials/`**, **`product-understanding/`**, and **`Certificate/`**.

Each folder includes its own **`config.json`** (for Ambassador Name, GID, Email, fixed responses, or Certificate settings) and its own **CSV file** (for participant names and email addresses).

---

## 📋 Quick Overview (CSV Locations & Run Commands)

| Module | Form / Task | CSV File Location | Config File | Run Command |
| :--- | :--- | :--- | :--- | :--- |
| **Product Trials** | **Pre-Survey** | `Product-Trials/producttrialsurvey/people.csv` | `Product-Trials/config.json` | `cd Product-Trials` → `python pre.py` |
| **Product Trials** | **Participant Feedback** | `Product-Trials/producttrialfeedback/response.csv` | `Product-Trials/config.json` | `cd Product-Trials` → `python main.py` |
| **Product Understanding** | **Pre-Survey** | `product-understanding/people.csv` | `product-understanding/config.json` | `cd product-understanding` → `python pre.py` |
| **Product Understanding** | **Post-Survey** | `product-understanding/people.csv` | `product-understanding/config.json` | `cd product-understanding` → `python post.py` |
| **Product Understanding** | **Both (Pre + Post Menu)** | `product-understanding/people.csv` | `product-understanding/config.json` | `cd product-understanding` → `python run_all.py` |
| **Certificate** | **Generate & Email Certificates** | `Certificate/participants.csv` | `Certificate/config.json` | `cd Certificate` → `python send_certificates.py` |

---

## 📁 Project Structure

```text
GSA-2026-27/
├── Product-Trials/
│   ├── config.json                  # Ambassador Name, GID, Email & fixed answers for Product Trials
│   ├── pre.py                       # Shortcut runner for Pre-Survey
│   ├── main.py                      # Shortcut runner for Feedback Form
│   ├── producttrialsurvey/
│   │   ├── people.csv               # Place Pre-Survey participant names & emails here
│   │   ├── pre.py                   # Pre-Survey automation script
│   │   └── submitted_pre.csv        # Auto-generated log (prevents duplicate submissions)
│   └── producttrialfeedback/
│       ├── response.csv             # Place Feedback participant details here
│       ├── main.py                  # Feedback automation script
│       └── submitted_feedback.csv   # Auto-generated log (prevents duplicate submissions)
├── product-understanding/
│   ├── config.json                  # Ambassador Name, GID, Email & fixed answers for Understanding
│   ├── people.csv                   # Place Understanding (Pre & Post) participant names & emails here
│   ├── pre.py                       # Pre-Survey automation script
│   ├── post.py                      # Post-Survey automation script
│   ├── run_all.py                   # Interactive menu (1=Pre, 2=Post, 3=Both)
│   ├── submitted_pre.csv            # Auto-generated log
│   └── submitted_post.csv           # Auto-generated log
├── Certificate/
│   ├── certificate_template.jpg     # Certificate template image
│   ├── config.json                  # Fixed Date, Signature, Gmail SMTP & layout settings
│   ├── participants.csv             # Place Certificate recipient names & emails here
│   ├── send_certificates.py         # Certificate generator & one-by-one email sender
│   ├── output/                      # Auto-generated personalized PDF/PNG certificates
│   └── sent_certificates.csv        # Auto-generated log (prevents duplicate emails)
├── requirements.txt                 # Python dependencies (playwright, pillow)
├── .gitignore
└── README.md
```

---

## ⚙️ Step 0: Installation (First-Time Setup)

Make sure **Python 3.10+** is installed on your machine.

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/GSA-2026-27.git
cd GSA-2026-27

# 2. Install required packages
pip install -r requirements.txt

# 3. Install Playwright Chromium browser
playwright install chromium
```

---

## 🧪 Part 1: Product Trials (`Product-Trials/`)

### Step 1 — Configure `Product-Trials/config.json`
Open **`Product-Trials/config.json`** and update your Ambassador details and fixed form values:

```json
{
  "ambassador": {
    "name": "Premjeet",
    "email": "premjeetrajbhar2@gmail.com",
    "gid": "733"
  },
  "run_settings": {
    "start_from_person": 1,
    "max_people": 0,
    "headless": false,
    "slow_mo_ms": 30,
    "max_attempts": 3,
    "page_timeout_ms": 90000
  },
  "defaults": {
    "college_name": "Kanpur Institute of Technology",
    "year_of_study": "2nd year",
    "branch": "Technology",
    "state": "Uttar Pradesh",
    "city": "Kanpur",
    "game_idea_concept": "Vayu-Flow: Streets of Shor - cultural stealth action game.",
    "gemini_chat_link": "https://gemini.google.com/",
    "google_doc_link": "https://docs.google.com/",
    "nano_banana_link": "https://gemini.google.com/"
  }
}
```
> **Note:** Setting `"max_people": 0` processes **all** rows in the CSV. Set a specific number (e.g., `50`) to limit submissions to the first 50 rows.

---

### Step 2 — Where and How to Add CSV Files

#### A) Pre-Survey CSV (`Product-Trials/producttrialsurvey/people.csv`)
Open **`Product-Trials/producttrialsurvey/people.csv`** and add participant names and emails in this format:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(A headerless 2-column format like `Aarav Sharma,aarav.sharma@gmail.com` is also supported automatically.)*

#### B) Participant Feedback CSV (`Product-Trials/producttrialfeedback/response.csv`)
Open **`Product-Trials/producttrialfeedback/response.csv`** and add your participant sheet using these column headers:

```csv
Full Name,College/University Name,College Website,Year of study,Gmail,Phone Number,What is your Game Idea Concept,Share the link to your Gemini chat where you brainstormed your Dream Game,Google Document Link,Nano Banana Generation Link
Aarav Sharma,Kanpur Institute of Technology,https://kit.ac.in/,2nd,aarav.sharma@gmail.com,9876543210,Vayu-Flow: Streets of Shor,https://gemini.google.com/app/...,https://docs.google.com/document/d/...,https://share.gemini.google/...
Priya Verma,Kanpur Institute of Technology,https://kit.ac.in/,3rd,priya.verma@gmail.com,9876543211,Skyward Tether,https://gemini.google.com/app/...,https://docs.google.com/document/d/...,https://share.gemini.google/...
```
> **Tip:** If any optional column (Phone, College, Year, Concept, or Links) is left blank, the script automatically fills it using the `defaults` section in `Product-Trials/config.json`.

---

### Step 3 — Run Product Trials

Open your terminal in the project root directory and run:

```bash
cd Product-Trials

# 1. Run Product Trial — Pre-Survey (reads producttrialsurvey/people.csv)
python pre.py

# 2. Run Product Trial — Participant Feedback (reads producttrialfeedback/response.csv)
python main.py
```

*(You can also navigate directly into `Product-Trials/producttrialsurvey` and run `python pre.py`, or `Product-Trials/producttrialfeedback` and run `python main.py`.)*

---

## 📚 Part 2: Product Understanding (`product-understanding/`)

Product Understanding consists of **2 forms** — **Pre-Survey** (`productunderstandingpre.geministudentambassador.com`) and **Post-Survey** (`productunderstandingpost.geministudentambassador.com`). Both forms share the **same `people.csv`** and the **same `config.json`**.

### Step 1 — Configure `product-understanding/config.json`
Open **`product-understanding/config.json`** and update your Ambassador details and fixed Pre/Post survey answers:

```json
{
  "ambassador": {
    "name": "Premjeet",
    "email": "premjeetrajbhar2@gmail.com",
    "gid": "733"
  },
  "run_settings": {
    "start_from_person": 1,
    "max_people": 0,
    "headless": false,
    "slow_mo_ms": 30,
    "max_attempts": 3,
    "page_timeout_ms": 90000
  },
  "product_understanding_pre": {
    "form_url": "https://productunderstandingpre.geministudentambassador.com/",
    "exam_platforms": ["Google Gemini", "ChatGPT", "Google Search"],
    "study_ai_tools": ["Google Gemini", "AI Mode", "ChatGPT"],
    "frequency_options": ["Multiple times a day", "Daily"],
    "confidence_rating": "5"
  },
  "product_understanding_post": {
    "form_url": "https://productunderstandingpost.geministudentambassador.com/",
    "know_feature_options": [
      "Yes, knew and used it",
      "Yes, knew but never used it",
      "Yes, knew and used it"
    ],
    "useful_part_options": [
      "All of the above",
      "Interactive Learning",
      "Diagnostic Quizzes"
    ],
    "useful_exam_options": ["Very useful", "Very useful", "Somewhat useful"],
    "future_use_options": ["Definitely", "Definitely", "Maybe"],
    "preferred_tool_for_notes": "Google Gemini",
    "confidence_rating": "5"
  }
}
```
> **What gets auto-filled:**
> - **Pre-Survey:** Full Name, Registered Gmail ID, Ambassador GID/Email, Exam Platforms, Study AI Tools, Usage Frequency, Confidence Rating (`5`), and the 7-tool Perception Matrix.
> - **Post-Survey:** Name, Gmail ID, Ambassador GID/Email, Feature Awareness, Most Useful Part of Study Notebooks, Exam Usefulness, Future Use, Preferred AI Tool (`Google Gemini`), and Confidence Rating (`5`).
> - Keep `"max_people": 0` to submit **all** participants in `people.csv`.

---

### Step 2 — Where and How to Add the CSV File (`product-understanding/people.csv`)

1. Open **`product-understanding/people.csv`** (this **single CSV file** is used for both Pre-Survey and Post-Survey).
2. Add each participant's **Full Name** and **Gmail** in this format:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(Important: Ensure there is at least one participant row below the `Full Name,Gmail` header, and close the file in Excel before running the script.)*

---

### Step 3 — Run Product Understanding

Open your terminal, navigate to `product-understanding`, and run:

```bash
cd product-understanding

# Option A: Run PRE-Survey only
python pre.py

# Option B: Run POST-Survey only
python post.py

# Option C: Interactive Menu (Recommended — run Pre, Post, or Both sequentially)
python run_all.py
```

When running `python run_all.py`, select from 3 options:
- **`1`** → Run **PRE-Survey** only (logged to `submitted_pre.csv`)
- **`2`** → Run **POST-Survey** only (logged to `submitted_post.csv`)
- **`3`** → Run **BOTH** sequentially (completes PRE-Survey for all participants first, then automatically runs POST-Survey)

> **Logs:** Pre-Survey progress is saved in `product-understanding/submitted_pre.csv` and Post-Survey progress in `product-understanding/submitted_post.csv`. Delete or clear these files when starting a new batch or switching Ambassadors.

---

## 🎓 Part 3: Certificate Generator & Email Automation (`Certificate/`)

This module automatically generates a **personalized certificate for every participant** (dynamic Name from CSV with **fixed Date and Signature** across all certificates) and **emails each participant their individual PDF/PNG certificate one by one**.

### Step 1 — Configure `Certificate/config.json`
Open **`Certificate/config.json`** and update:
- **`certificate.date`**: Fixed event date applied to all certificates (e.g., `"06 Dec 2026"`).
- **`certificate.signature_text`**: Cursive script text signature (e.g., `"Premjeet"`), **OR** place a PNG/JPG signature image inside `Certificate/` and set `"signature_image": "signature.png"`.
- **`email.sender_email`**: Your Gmail address.
- **`email.app_password`**: Your **16-character Google App Password**.

#### 🔑 How to Create a Gmail App Password (Takes 1 Minute):
1. Open [Google Account Security](https://myaccount.google.com/security) and enable **2-Step Verification**.
2. Go to [Google App Passwords](https://myaccount.google.com/apppasswords).
3. Enter any app name (e.g., `Certificate Sender`) and click **Create**.
4. Copy the generated **16-character password** and paste it into `"app_password"` inside `Certificate/config.json`.
> ⚠️ **Security Warning:** Never commit or push your real `app_password` to a public GitHub repository!

---

### Step 2 — Where and How to Add the CSV File (`Certificate/participants.csv`)

Open **`Certificate/participants.csv`** and list all recipients' **Full Name** and **Gmail**:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(Each recipient strictly receives only their own personalized certificate in a dedicated email thread.)*

---

### Step 3 — Run Certificate Automation

Open your terminal, navigate to `Certificate`, and run:

```bash
cd Certificate

# Option A: Interactive Menu (Recommended)
python send_certificates.py

# Option B: Direct CLI Commands
python send_certificates.py --preview "Aarav Sharma"   # 1. Generate a preview image/PDF in output/ to verify alignment
python send_certificates.py --generate-only            # 2. Generate all PDF certificates locally without emailing
python send_certificates.py --send                     # 3. Generate and email certificates one by one
python send_certificates.py --reset-log                # 4. Clear sent_certificates.csv to start a fresh batch
```

> **Auto-Resume:** Every successfully delivered email is logged in `Certificate/sent_certificates.csv`. If the script stops midway, re-running `--send` automatically skips recipients who have already received their certificate.

---

## 💡 Preparing CSV Files from Excel or Google Sheets

1. **Google Sheets:** Go to `File` → `Download` → **Comma Separated Values (.csv)**.
2. **Microsoft Excel:** Go to `File` → `Save As` → **CSV UTF-8 (Comma delimited) (*.csv)**.
3. Rename the exported file and place it in the corresponding folder:
   - Product Trial Pre-Survey → `Product-Trials/producttrialsurvey/people.csv`
   - Product Trial Feedback → `Product-Trials/producttrialfeedback/response.csv`
   - Product Understanding (Pre & Post) → `product-understanding/people.csv`
   - Certificate Generator & Email Sender → `Certificate/participants.csv`
4. **Important:** Close the CSV file in Microsoft Excel before running any script (Excel locks open CSV files).

---

## 🔄 Auto-Resume & Starting a Fresh Batch

- Every confirmed submission or sent certificate is recorded in its respective lockfile:
  - `Product-Trials/producttrialsurvey/submitted_pre.csv`
  - `Product-Trials/producttrialfeedback/submitted_feedback.csv`
  - `product-understanding/submitted_pre.csv`
  - `product-understanding/submitted_post.csv`
  - `Certificate/sent_certificates.csv`
- **Resuming after interruption:** Simply run the same command again — already processed emails are automatically skipped.
- **Starting a new batch or Ambassador:** Delete or clear the lockfile in that folder, update `config.json` and the CSV file, and run again.

---

## 🛟 Troubleshooting

| Issue | Solution |
| :--- | :--- |
| `ValueError: No valid Name + Email rows found` | Ensure your CSV file contains participant rows beneath the header row. |
| `PermissionError` / File locked | Close the CSV file in Microsoft Excel before running the Python script. |
| Browser does not launch | Run `playwright install chromium` once in your terminal. |
| `Gmail credentials not configured` | Add your 16-character Google App Password to `email.app_password` in `Certificate/config.json`. |
| Run silently without opening browser UI | Set `"headless": true` inside the module's `config.json`. |
| Resume from a specific row (e.g., row 25) | Set `"start_from_person": 25` inside `config.json`. |

---

## 👨‍💻 Author & Support

For any help, customization, or queries regarding this project, feel free to reach out:

- **Author:** **Premjeet**
- **Email:** [premjeetrajbhar2@gmail.com](mailto:premjeetrajbhar2@gmail.com)
- **LinkedIn:** [Connect on LinkedIn](https://www.linkedin.com/in/your-linkedin-profile) *(replace with your LinkedIn URL)*
- **Mobile / WhatsApp:** `+91-XXXXXXXXXX` *(replace with your mobile number)*

---

## 📄 Disclaimer

This project is built for educational and event-automation workflow assistance. Please use it responsibly in accordance with program guidelines.
