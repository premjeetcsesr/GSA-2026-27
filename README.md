# 🚀 Google Student Ambassador (GSA) — Form Automation Suite

A clean, config-driven Playwright automation project for **Google Student Ambassador (GSA)** Tally forms — organized into two completely independent folders: **`Product-Trials/`** and **`product-understanding/`**, each with its own **`config.json`** and CSV files.

---

## ✨ Key Features

- **100% Independent Folders**:
  - `Product-Trials/` has its own `config.json`, `producttrialsurvey/people.csv`, and `producttrialfeedback/response.csv`.
  - `product-understanding/` has its own `config.json` and `people.csv`.
- **Easy JSON Configuration**: Change Ambassador Name, GID, Email, College, Branch, State, City, ratings, prompts, and fixed options inside each folder's `config.json` — no Python code changes needed!
- **Smart CSV Loader**: Supports full columns as well as minimal `Full Name, Gmail` rows (missing optional fields fall back to `config.json` defaults).
- **Auto-Resume & Duplicate Protection**: Each form maintains its own `submitted_*.csv` lockfile so already-submitted emails are automatically skipped.

---

## 📁 Project Structure

```text
gsa/
├── Product-Trials/
│   ├── config.json                 # Ambassador Name, GID, Email & Product-Trials fixed data
│   ├── producttrialsurvey/
│   │   ├── people.csv              # Pre-Survey participant names & emails
│   │   ├── pre.py                  # Product Trial Pre-Survey automation
│   │   └── submitted_pre.csv       # Auto-generated log
│   ├── producttrialfeedback/
│   │   ├── response.csv            # Feedback participant details
│   │   ├── main.py                 # Product Trial Feedback automation
│   │   └── submitted_feedback.csv  # Auto-generated log
│   ├── pre.py                      # Shortcut: run Pre-Survey from Product-Trials/
│   └── main.py                     # Shortcut: run Feedback from Product-Trials/
├── product-understanding/
│   ├── config.json                 # Ambassador Name, GID, Email & Understanding fixed data
│   ├── people.csv                  # Product Understanding participant names & emails
│   ├── pre.py                      # Product Understanding Pre-Survey automation
│   ├── post.py                     # Product Understanding Post-Survey automation
│   ├── run_all.py                  # Interactive menu (Pre / Post / Both)
│   ├── submitted_pre.csv           # Auto-generated log
│   └── submitted_post.csv          # Auto-generated log
├── requirements.txt                # Python dependencies
├── .gitignore                      # Keeps logs & backups out of Git
└── README.md                       # Project documentation
```

---

## ⚙️ Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

### 2. Install Dependencies
Requires **Python 3.10+**:
```bash
pip install -r requirements.txt
playwright install chromium
```

---

## ▶️ How to Run

### 1️⃣ Product Trials (`Product-Trials/`)

1. Edit **`Product-Trials/config.json`** to set your Ambassador Name, Email, GID, Branch, State, City, and fixed form answers.
2. Add participant emails:
   - Pre-Survey: **`Product-Trials/producttrialsurvey/people.csv`**
   - Feedback Form: **`Product-Trials/producttrialfeedback/response.csv`**
3. Run:
```bash
cd Product-Trials

# Run Product Trial — Pre-Survey
python pre.py

# Run Product Trial — Participant Feedback
python main.py
```

---

### 2️⃣ Product Understanding (`product-understanding/`)

1. Edit **`product-understanding/config.json`** to set your Ambassador Name, Email, GID, and survey options.
2. Add participant names & emails in **`product-understanding/people.csv`**:
   ```csv
   Full Name,Gmail
   Aarav Sharma,aarav.sharma@gmail.com
   Priya Verma,priya.verma@gmail.com
   ```
3. Run:
```bash
cd product-understanding

# Run Pre-Survey only
python pre.py

# Run Post-Survey only
python post.py

# Interactive menu (Pre, Post, or Both sequentially)
python run_all.py
```

---

## 🛠️ Example `config.json`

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
  }
}
```
> **Tip:** `"max_people": 0` submits **all** rows in the CSV. Set `"headless": true` to run silently without a visible browser window.

---

## 👨‍💻 Author & Support

For any help, customization, or queries regarding this project, feel free to reach out:

- **Author:** **Premjeet**
- **Email:** [premjeetrajbhar2@gmail.com](mailto:premjeetrajbhar2@gmail.com)
- **LinkedIn:** [Connect on LinkedIn](https://www.linkedin.com/in/your-linkedin-profile) *(replace with your LinkedIn URL)*
- **Mobile / WhatsApp:** `+91-XXXXXXXXXX` *(replace with your mobile number)*

---

## 📄 Disclaimer

This project is built for educational and event-automation workflow assistance. Please use responsibly in accordance with program guidelines.
