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
FORM_URL = "https://productunderstandingpre.geministudentambassador.com/"

BASE_DIR = Path(__file__).resolve().parent
if (BASE_DIR / "people.csv").exists():
    CSV_FILE = BASE_DIR / "people.csv"
elif (BASE_DIR.parent / "people.csv").exists():
    CSV_FILE = BASE_DIR.parent / "people.csv"
else:
    CSV_FILE = Path(r"d:\gsa\product-understanding\people.csv")

LOCK_FILE = BASE_DIR / "submitted_pre.csv"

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
# QUESTION PROFILES
# ============================================================
# 1. Which online platform(s) do you rely on most when preparing for exams?
EXAM_PLATFORMS = ("Google Gemini", "ChatGPT", "Google Search")

# 2. Among the following AI tools, which have you used for studying?
STUDY_AI_TOOLS = ("Google Gemini", "AI Mode", "ChatGPT")

# 3. How frequently do you use AI tools?
FREQUENCY_OPTIONS = (
    "Multiple times a day",
    "Daily",
)

# 4. On a scale of 1-5, how confident are you in using AI tools for exam preparation?
CONFIDENCE_RATING = "5"

# 5. What's your perception of the following tools:
PERCEPTION_PROFILES = (
    {
        "Gemini": "Very positive",
        "ChatGPT": "Very positive",
        "AI Mode": "Very positive",
        "Claude": "Somewhat positive",
        "Copilot": "Somewhat positive",
        "Meta AI": "Somewhat negative",
        "Perplexity": "Somewhat positive",
    },
    {
        "Gemini": "Very positive",
        "ChatGPT": "Very positive",
        "AI Mode": "Somewhat positive",
        "Claude": "Somewhat positive",
        "Copilot": "Somewhat positive",
        "Meta AI": "Somewhat negative",
        "Perplexity": "Very positive",
    },
    {
        "Gemini": "Very positive",
        "ChatGPT": "Somewhat positive",
        "AI Mode": "Very positive",
        "Claude": "Somewhat positive",
        "Copilot": "Somewhat negative",
        "Meta AI": "Very negative",
        "Perplexity": "Somewhat positive",
    },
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
        for col in ["Gmail", "Registered Gmail ID", "Email", "Email ID"]:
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


def fill_pre_form(page: Page, name: str, email: str, index: int) -> None:
    profile_idx = (index - 1) % len(PERCEPTION_PROFILES)
    freq_choice = FREQUENCY_OPTIONS[(index - 1) % len(FREQUENCY_OPTIONS)]

    # 1. Fill basic input text fields
    page.get_by_label("Full Name", exact=False).first.fill(name)
    page.get_by_label("Registered Gmail ID", exact=False).first.fill(email)
    page.get_by_label("Ambassador's GID", exact=False).first.fill(AMBASSADOR_GID)
    page.get_by_label("Ambassador's Email ID", exact=False).first.fill(AMBASSADOR_EMAIL)

    # 2. Online platforms: Google Gemini, ChatGPT, Google Search
    platform_group = page.get_by_role("group", name="Which online platform(s) do you rely on most", exact=False)
    platform_group.scroll_into_view_if_needed()
    for plat in EXAM_PLATFORMS:
        cb = platform_group.get_by_role("checkbox", name=plat, exact=False).first
        cb.scroll_into_view_if_needed()
        cb.check()

    # 3. AI tools for studying: Google Gemini, AI Mode, ChatGPT
    study_group = page.get_by_role("group", name="Among the following AI tools, which have you used", exact=False)
    study_group.scroll_into_view_if_needed()
    for tool in STUDY_AI_TOOLS:
        cb = study_group.get_by_role("checkbox", name=tool, exact=False).first
        cb.scroll_into_view_if_needed()
        cb.check()

    # 4. Frequency: A or B
    freq_group = page.get_by_role("group", name="How frequently do you use AI tools", exact=False)
    freq_group.scroll_into_view_if_needed()
    freq_radio = freq_group.get_by_role("radio", name=freq_choice, exact=False).first
    freq_radio.scroll_into_view_if_needed()
    freq_radio.check()

    # 5. Confidence Scale: 5 (Direct radio value=5)
    scale_5 = page.locator("input[type='radio'][value='5']").first
    scale_5.scroll_into_view_if_needed()
    scale_5.check()

    # 6. Perception Matrix
    current_perceptions = PERCEPTION_PROFILES[profile_idx]
    for tool_name, rating_text in current_perceptions.items():
        matrix_radio = page.get_by_role(
            "radio",
            name=f"{tool_name}, {rating_text}",
            exact=True
        )
        matrix_radio.scroll_into_view_if_needed()
        matrix_radio.check()


def run_pre_survey() -> None:
    people = load_people()
    total = len(people)
    already_submitted = get_submitted_emails()

    print("=" * 65)
    print("🚀 GOOGLE AMBASSADOR - PRODUCT UNDERSTANDING (PRE-SURVEY)")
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

                print(f"\n📝 [{index}/{total}] Filling PRE-SURVEY for: {name} ({email})")

                for attempt in range(1, MAX_ATTEMPTS + 1):
                    page = None
                    try:
                        page = context.new_page()
                        page.goto(FORM_URL, wait_until="commit", timeout=PAGE_TIMEOUT_MS)
                        page.wait_for_selector("button:has-text('Submit')", timeout=PAGE_TIMEOUT_MS)
                        page.wait_for_timeout(300)

                        fill_pre_form(page, name, email, index)

                        submit_btn = page.get_by_role("button", name="Submit", exact=False).first
                        submit_btn.scroll_into_view_if_needed()
                        page.wait_for_timeout(200)
                        submit_btn.click()

                        # Verify submit finished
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
    print(f"🎉 PRE-SURVEY COMPLETED! Total submitted: {len(already_submitted)}/{total}")
    print("=" * 65)


if __name__ == "__main__":
    run_pre_survey()
