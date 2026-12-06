# 🚀 Google Student Ambassador (GSA 2026-27) — Form Automation Suite

A clean, config-driven Playwright & Pillow automation suite for **Google Student Ambassador (GSA)** workflows — cleanly organized into three independent modules: **`Product-Trials/`**, **`product-understanding/`**, and **`Certificate/`**.

Each folder has its own **`config.json`** (for Ambassador Name, GID, Email, fixed answers, or Certificate settings) and its own **CSV file** (for participant names & emails).

---

## 📋 Quick Overview (Kaunsi CSV Kahan Lagani Hai & Kaise Run Karna Hai)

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
│   │   ├── people.csv               # 👈 Put Pre-Survey emails here
│   │   ├── pre.py                   # Pre-Survey automation script
│   │   └── submitted_pre.csv        # Auto-generated log (prevents duplicates)
│   └── producttrialfeedback/
│       ├── response.csv             # 👈 Put Feedback participant details here
│       ├── main.py                  # Feedback automation script
│       └── submitted_feedback.csv   # Auto-generated log (prevents duplicates)
├── product-understanding/
│   ├── config.json                  # Ambassador Name, GID, Email & fixed answers for Understanding
│   ├── people.csv                   # 👈 Put Understanding (Pre & Post) emails here
│   ├── pre.py                       # Pre-Survey automation script
│   ├── post.py                      # Post-Survey automation script
│   ├── run_all.py                   # Interactive menu (1=Pre, 2=Post, 3=Both)
│   ├── submitted_pre.csv            # Auto-generated log
│   └── submitted_post.csv           # Auto-generated log
├── Certificate/
│   ├── certificate_template.jpg     # Certificate template image
│   ├── config.json                  # Fixed Date, Signature, Gmail SMTP & layout settings
│   ├── participants.csv             # 👈 Put Certificate recipient names & emails here
│   ├── send_certificates.py         # Certificate generator & 1-by-1 email sender
│   ├── output/                      # Auto-generated personalized PDF/PNG certificates
│   └── sent_certificates.csv        # Auto-generated log (prevents duplicate emails)
├── requirements.txt                 # Python dependencies (playwright, pillow)
├── .gitignore
└── README.md
```

---

## ⚙️ Step 0: Installation (First-Time Setup)

Make sure **Python 3.10+** is installed on your system.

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
> **Note:** `"max_people": 0` means submit **ALL** rows in the CSV. Change it to a number (e.g., `50`) if you only want to submit the first 50 rows.

---

### Step 2 — CSV Files Kahan Aur Kaise Lagani Hain

#### A) Pre-Survey CSV (`Product-Trials/producttrialsurvey/people.csv`)
Open **`Product-Trials/producttrialsurvey/people.csv`** and add participant names & emails in this exact format:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(Even headerless 2-column format `Aarav Sharma,aarav.sharma@gmail.com` is supported automatically!)*

#### B) Participant Feedback CSV (`Product-Trials/producttrialfeedback/response.csv`)
Open **`Product-Trials/producttrialfeedback/response.csv`** and paste your participant sheet with these headers:

```csv
Full Name,College/University Name,College Website,Year of study,Gmail,Phone Number,What is your Game Idea Concept,Share the link to your Gemini chat where you brainstormed your Dream Game,Google Document Link,Nano Banana Generation Link
Aarav Sharma,Kanpur Institute of Technology,https://kit.ac.in/,2nd,aarav.sharma@gmail.com,9876543210,Vayu-Flow: Streets of Shor,https://gemini.google.com/app/...,https://docs.google.com/document/d/...,https://share.gemini.google/...
Priya Verma,Kanpur Institute of Technology,https://kit.ac.in/,3rd,priya.verma@gmail.com,9876543211,Skyward Tether,https://gemini.google.com/app/...,https://docs.google.com/document/d/...,https://share.gemini.google/...
```
> **Tip:** If any optional column (like Phone, College, Year, Concept, or Links) is blank, the script automatically fills it from `defaults` in `Product-Trials/config.json`.

---

### Step 3 — Run Product Trials

Open your terminal in the project root and run:

```bash
cd Product-Trials

# 1. Run Product Trial — Pre-Survey (uses producttrialsurvey/people.csv)
python pre.py

# 2. Run Product Trial — Participant Feedback (uses producttrialfeedback/response.csv)
python main.py
```

*(You can also `cd Product-Trials/producttrialsurvey` and run `python pre.py`, or `cd Product-Trials/producttrialfeedback` and run `python main.py`.)*

---

## 📚 Part 2: Product Understanding (`product-understanding/`)

Product Understanding me **2 forms** hote hain — **Pre-Survey** (`productunderstandingpre.geministudentambassador.com`) aur **Post-Survey** (`productunderstandingpost.geministudentambassador.com`). Dono forms **ek hi `people.csv`** aur **ek hi `config.json`** use karte hain!

### Step 1 — Configure `product-understanding/config.json`
Open **`product-understanding/config.json`** and update your Ambassador details aur Pre/Post survey ke fixed answers:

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
> **Note:**
> - **Pre-Survey** me: Full Name, Registered Gmail ID, Ambassador GID/Email, Exam Platforms, Study AI Tools, Frequency, Confidence Rating (`5`), aur 7-tool Perception Matrix automatically fill hota hai.
> - **Post-Survey** me: Name, Gmail ID, Ambassador GID/Email, Feature Awareness, Most Useful Part of Study Notebooks, Exam Usefulness, Future Use, Preferred AI Tool (`Google Gemini`), aur Confidence Rating (`5`) automatically fill hota hai.
> - `"max_people": 0` rakhenge to `people.csv` ke **sabhi participants** submit honge.

---

### Step 2 — CSV File Kahan Aur Kaise Lagani Hai (`product-understanding/people.csv`)

1. **`product-understanding/people.csv`** file open karein (yahi **ek single CSV file** dono Pre-Survey aur Post-Survey me use hoti hai).
2. Usme har participant ka **Full Name** aur **Gmail** is format me daal dein:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(Important: Header line `Full Name,Gmail` ke neeche kam se kam 1 email row honi chahiye, aur file ko Excel me close kar dein run karne se pehle.)*

---

### Step 3 — Run Product Understanding

Terminal open karein aur `product-understanding` folder me jaakar run karein:

```bash
cd product-understanding

# Option A: Sirf PRE-Survey run karne ke liye
python pre.py

# Option B: Sirf POST-Survey run karne ke liye
python post.py

# Option C: Interactive Menu (Recommended — Pre, Post, ya Dono ek sath)
python run_all.py
```

Jab aap `python run_all.py` run karenge to terminal me 3 options aayenge:
- **`1`** → Sirf **PRE-Survey** chalega (`submitted_pre.csv` me save hoga)
- **`2`** → Sirf **POST-Survey** chalega (`submitted_post.csv` me save hoga)
- **`3`** → **DONO ek ke baad ek** chalenge (pehle saare participants ka PRE-Survey, phir automatically sabka POST-Survey)

> **Logs:** Pre-Survey ka progress `product-understanding/submitted_pre.csv` me aur Post-Survey ka progress `product-understanding/submitted_post.csv` me save hota hai. Naye Ambassador / naye batch ke liye in dono files ko clear ya delete kar dein.

---

## 🎓 Part 3: Certificate Generator & Email Automation (`Certificate/`)

Is module se aap **automatically har participant ke naam ka personalized certificate** generate kar sakte hain (Name CSV se dynamic rahega, **Date aur Signature sabme fixed** rahenge) aur **ek-ek karke sabke Gmail par PDF/PNG certificate send** kar sakte hain!

### Step 1 — Configure `Certificate/config.json`
Open **`Certificate/config.json`** and update:
- **`certificate.date`**: Event date (sabhi certificates me same rahegi, e.g., `"06 Dec 2026"`)
- **`certificate.signature_text`**: Cursive text signature (e.g., `"Premjeet"`), **YA** agar asli PNG/JPG signature lagana ho to file `Certificate/` folder me rakh kar `"signature_image": "signature.png"` set kar dein
- **`email.sender_email`**: Aapka Gmail address
- **`email.app_password`**: Aapka **16-character Google App Password**

#### 🔑 Gmail App Password Kaise Banayein (1 Minute):
1. [Google Account Security](https://myaccount.google.com/security) par jayein aur **2-Step Verification ON** karein.
2. [Google App Passwords](https://myaccount.google.com/apppasswords) open karein.
3. App name likhein (e.g. `Certificate Sender`) → **Create** click karein.
4. Jo **16-letter code** milega, use `Certificate/config.json` me `"app_password"` ke andar paste kar dein.
> ⚠️ **Security Tip:** Apna real `app_password` kabhi GitHub par push mat kariyega!

---

### Step 2 — CSV File Kahan Aur Kaise Lagani Hai (`Certificate/participants.csv`)

Open **`Certificate/participants.csv`** aur sabhi participants ke **Full Name** aur **Gmail** daal dein:

```csv
Full Name,Gmail
Aarav Sharma,aarav.sharma@gmail.com
Priya Verma,priya.verma@gmail.com
Rahul Singh,rahul.singh@gmail.com
```
*(Har student ko sirf aur sirf uske apne naam ka certificate uske apne Gmail par alag email thread me jayega!)*

---

### Step 3 — Run Certificate Automation

Terminal open karein aur `Certificate` folder me jaakar run karein:

```bash
cd Certificate

# Option A: Interactive Menu (Recommended)
python send_certificates.py

# Option B: Direct Commands
python send_certificates.py --preview "Aarav Sharma"   # 1. Sample preview check karne ke liye (output/ me)
python send_certificates.py --generate-only            # 2. Sirf sabke PDF certificates generate karne ke liye
python send_certificates.py --send                     # 3. Generate karke 1-by-1 sabke email par send karne ke liye
python send_certificates.py --reset-log                # 4. Naye batch ke liye sent_certificates.csv reset karne ke liye
```

> **Auto-Resume:** Har successfully sent email `Certificate/sent_certificates.csv` me record hota hai — agar internet ya script beech me ruk jaye to dubara `--send` chalane par already sent participants skip ho jayenge.

---

## 💡 How to Prepare Your CSV File from Excel / Google Sheets

1. In **Google Sheets**: `File` → `Download` → **Comma Separated Values (.csv)**.
2. In **Microsoft Excel**: `File` → `Save As` → **CSV UTF-8 (Comma delimited) (*.csv)**.
3. Rename the downloaded file and place it in the exact path:
   - Product Trial Pre-Survey → `Product-Trials/producttrialsurvey/people.csv`
   - Product Trial Feedback → `Product-Trials/producttrialfeedback/response.csv`
   - Product Understanding (Pre & Post) → `product-understanding/people.csv`
   - Certificate Generator & Email Sender → `Certificate/participants.csv`
4. **Important:** Close the CSV file in Excel before running the script (Excel locks files while open).

---

## 🔄 Auto-Resume & Starting a Fresh Batch

- Every confirmed submission is automatically recorded in its folder's lockfile:
  - `Product-Trials/producttrialsurvey/submitted_pre.csv`
  - `Product-Trials/producttrialfeedback/submitted_feedback.csv`
  - `product-understanding/submitted_pre.csv`
  - `product-understanding/submitted_post.csv`
- **If the script stops mid-way**, just run the same command again — already submitted emails are **automatically skipped**.
- **If you want to submit for a NEW Ambassador or fresh list**, delete (or clear) the `submitted_*.csv` file in that folder, update `config.json` & the CSV file, and run again.

---

## 🛟 Troubleshooting

| Problem | Solution |
| :--- | :--- |
| `ValueError: No valid Name + Email rows found` | Make sure your `people.csv` / `response.csv` has participant rows below the header (not just the header line). |
| `PermissionError` / file locked | Close the CSV file in Microsoft Excel before running Python. |
| Browser does not launch | Run `playwright install chromium` once in your terminal. |
| Want to run silently in background | Set `"headless": true` inside the folder's `config.json`. |
| Want to start from row 25 | Set `"start_from_person": 25` inside `config.json`. |

---

## 👨‍💻 Author & Support

For any help, customization, or queries regarding this project, feel free to contact:

- **Author:** **Premjeet**
- **Email:** [premjeetrajbhar2@gmail.com](mailto:premjeetrajbhar2@gmail.com)
- **LinkedIn:** [Connect on LinkedIn](https://www.linkedin.com/in/your-linkedin-profile) *(replace with your LinkedIn URL)*
- **Mobile / WhatsApp:** `+91-XXXXXXXXXX` *(replace with your mobile number)*

---

## 📄 Disclaimer

This project is built for educational and event-automation workflow assistance. Please use it responsibly in accordance with program guidelines.
