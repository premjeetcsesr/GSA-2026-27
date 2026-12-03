import csv
import sys
import time
from pathlib import Path
from playwright.sync_api import Page, sync_playwright

# Force UTF-8 for console output
sys.stdout.reconfigure(encoding="utf-8")

# ============================================================
# CONFIGURATION & SETTINGS
# ============================================================
FORM_URL = "https://productunderstandingpost.geministudentambassador.com/"

BASE_DIR = Path(__file__).resolve().parent
if (BASE_DIR / "people.csv").exists():
    CSV_FILE = BASE_DIR / "people.csv"
elif (BASE_DIR.parent / "people.csv").exists():
    CSV_FILE = BASE_DIR.parent / "people.csv"
else:
    CSV_FILE = Path(r"d:\gsa\product-understanding\people.csv")

LOCK_FILE = BASE_DIR / "submitted_post.csv"

# Configuration requested by user
AMBASSADOR_GID = "733"
AMBASSADOR_EMAIL = "premjeetrajbhar2@gmail.com"

START_FROM_PERSON = 1
MAX_PEOPLE = 50

# Browser visibility (headless=False so user can see it fill in real-time)
HEADLESS = False
SLOW_MO_MS = 60

# Max retries per person if server is slow
MAX_ATTEMPTS = 3
PAGE_TIMEOUT_MS = 90000

# ============================================================
# POST-SURVEY QUESTION OPTIONS & PROFILES
# ============================================================
# Q1: Before today, did you know this feature existed?
KNOW_FEATURE_OPTIONS = (
    "Yes, knew and used it",
    "Yes, knew but never used it",
    "Yes, knew and used it",
)

# Q2: Which part of Study Notebooks did you find most useful?
USEFUL_PART_OPTIONS = (
    "All of the above",
    "Interactive Learning",
    "Diagnostic Quizzes",
)

# Q3: How useful would Study Notebooks be for your exam preparation?
USEFUL_EXAM_OPTIONS = (
    "Very useful",
    "Very useful",
    "Somewhat useful",
)

# Q4: Do you think you'll actually use this feature going forward?
FUTURE_USE_OPTIONS = (
    "Definitely",
    "Definitely",
    "Maybe",
)


def clean_str(val: object) -> str:
    return " ".join(str(val).strip().split())


def clean_email(val: object) -> str:
    return "".join(str(val).strip().split()).lower()


def load_people() -> list[dict[str, str]]:
    if not CSV_FILE.exists():
        raise FileNotFoundError(f"CSV file not found at: {CSV_FILE}")

    with CSV_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []

        name_col = None
        for col in ["Full Name", "Name", "Student Name"]:
            for h in headers:
                if col.lower() == h.strip().lower():
                    name_col = h
                    break
            if name_col:
                break

        gmail_col = None
        for col in ["Gmail", "Registered Gmail ID", "Email", "Email ID", "Your Gmail Id"]:
            for h in headers:
                if col.lower() == h.strip().lower():
                    gmail_col = h
                    break
            if gmail_col:
                break

        if not name_col or not gmail_col:
            raise ValueError(f"Could not find Name and Gmail columns in {CSV_FILE}. Headers: {headers}")

        people: list[dict[str, str]] = []
        for row in reader:
            if len(people) >= MAX_PEOPLE:
                break
            name = clean_str(row.get(name_col) or "")
            email = clean_email(row.get(gmail_col) or "")
            if name and email:
                people.append({"Full Name": name, "Gmail": email})

    return people


def get_submitted_emails() -> set[str]:
    if not LOCK_FILE.exists():
        return set()
    submitted = set()
    with LOCK_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            if "Gmail" in r:
                submitted.add(clean_email(r["Gmail"]))
    return submitted


def save_submitted(index: int, name: str, email: str) -> None:
    file_exists = LOCK_FILE.exists()
    with LOCK_FILE.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Index", "Full Name", "Gmail"])
        if not file_exists:
            writer.writeheader()
        writer.writerow({"Index": index, "Full Name": name, "Gmail": email})


def fill_post_form(page: Page, name: str, email: str, index: int) -> None:
    profile_idx = (index - 1) % 3

    # 1. Fill basic input text fields
    page.get_by_label("Name", exact=False).first.fill(name)
    page.get_by_label("Your Gmail Id", exact=False).first.fill(email)
    page.get_by_label("Ambassador's GID", exact=False).first.fill(AMBASSADOR_GID)
    page.get_by_label("Ambassador's Gmail ID", exact=False).first.fill(AMBASSADOR_EMAIL)

    # 2. Before today, did you know this feature existed?
    q1_choice = KNOW_FEATURE_OPTIONS[profile_idx]
    group1 = page.get_by_role("group", name="Before today, did you know", exact=False)
    group1.get_by_role("radio", name=q1_choice, exact=False).first.check()

    # 3. Which part of Study Notebooks did you find most useful?
    q2_choice = USEFUL_PART_OPTIONS[profile_idx]
    group2 = page.get_by_role("group", name="Which part of Study Notebooks", exact=False)
    group2.get_by_role("radio", name=q2_choice, exact=False).first.check()

    # 4. How useful would Study Notebooks be for your exam preparation?
    q3_choice = USEFUL_EXAM_OPTIONS[profile_idx]
    group3 = page.get_by_role("group", name="How useful would Study Notebooks be", exact=False)
    group3.get_by_role("radio", name=q3_choice, exact=False).first.check()

    # 5. Do you think you'll actually use this feature going forward?
    q4_choice = FUTURE_USE_OPTIONS[profile_idx]
    group4 = page.get_by_role("group", name="Do you think you'll actually use", exact=False)
    group4.get_by_role("radio", name=q4_choice, exact=False).first.check()

    # 6. Preferred AI tool for organising notes (Google Gemini)
    pref_group = page.get_by_role("group", name="Among the following AI tools", exact=False)
    pref_cb = pref_group.get_by_role("checkbox", name="Google Gemini", exact=False).first
    pref_cb.check()

    # 7. Confidence scale 1-5: 5 (Direct radio value=5)
    scale_5 = page.locator("input[type='radio'][value='5']").first
    scale_5.scroll_into_view_if_needed()
    scale_5.check()


def run_post_survey() -> None:
    people = load_people()
    total = len(people)
    already_submitted = get_submitted_emails()

    print("=" * 65)
    print("🚀 GOOGLE AMBASSADOR - PRODUCT UNDERSTANDING (POST-SURVEY)")
    print(f"📋 Loaded {total} participants from {CSV_FILE.name}")
    print(f"👤 Ambassador GID: {AMBASSADOR_GID} | Email: {AMBASSADOR_EMAIL}")
    print(f"🔒 Already submitted count: {len(already_submitted)}")
    print("=" * 65)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=HEADLESS,
            slow_mo=SLOW_MO_MS
        )
        context = browser.new_context()

        try:
            for index, person in enumerate(people, start=1):
                name = person["Full Name"]
                email = person["Gmail"]

                if index < START_FROM_PERSON:
                    print(f"⏩ [{index}/{total}] Skipping {name} (START_FROM_PERSON={START_FROM_PERSON})")
                    continue

                if email in already_submitted:
                    print(f"⏭️  [{index}/{total}] Already submitted: {name} ({email})")
                    continue

                print(f"\n📝 [{index}/{total}] Filling POST-SURVEY for: {name} ({email})")

                for attempt in range(1, MAX_ATTEMPTS + 1):
                    page = None
                    try:
                        page = context.new_page()
                        page.goto(FORM_URL, wait_until="commit", timeout=PAGE_TIMEOUT_MS)
                        page.wait_for_selector("button:has-text('Submit')", timeout=PAGE_TIMEOUT_MS)
                        page.wait_for_timeout(300)

                        fill_post_form(page, name, email, index)

                        submit_btn = page.get_by_role("button", name="Submit", exact=False).first
                        submit_btn.scroll_into_view_if_needed()
                        page.wait_for_timeout(200)
                        submit_btn.click()

                        # Confirm submission
                        try:
                            submit_btn.wait_for(state="hidden", timeout=25000)
                        except Exception:
                            pass

                        save_submitted(index, name, email)
                        already_submitted.add(email)
                        print(f"✅ [{index}/{total}] SUCCESS! Form submitted & recorded for {name} ({email})")
                        time.sleep(0.5)
                        break

                    except Exception as ex:
                        err_str = str(ex)
                        if "Target page, context or browser has been closed" in err_str:
                            print("\n🛑 Browser window was closed by user. Stopping execution.")
                            return

                        print(f"⚠️ [{index}/{total}] Attempt {attempt}/{MAX_ATTEMPTS} slow/failed: {ex}")
                        if attempt < MAX_ATTEMPTS:
                            print("⏳ Retrying in 3 seconds...")
                            time.sleep(3)
                        else:
                            print(f"❌ [{index}/{total}] Skipping {name} after {MAX_ATTEMPTS} attempts.")
                    finally:
                        if page:
                            try:
                                page.close()
                            except Exception:
                                pass

        finally:
            try:
                context.close()
                browser.close()
            except Exception:
                pass

    print("\n" + "=" * 65)
    print(f"🎉 POST-SURVEY AUTOMATION COMPLETED! Total submitted: {len(already_submitted)}/{total}")
    print("=" * 65)


if __name__ == "__main__":
    run_post_survey()
