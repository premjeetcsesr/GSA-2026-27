import csv
import functools
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Locator, Page, sync_playwright

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
print = functools.partial(print, flush=True)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
DEFAULT_CSV_FILE = BASE_DIR / "people.csv"
LOCK_FILE = BASE_DIR / "submitted_pre.csv"

# December Pre-Survey exact radio choice IDs
PRESENTATION_TOOL_IDS = {
    "google slides": "choice_340d6274-7f84-4118-a425-113f1730ec39",
    "powerpoint": "choice_e71aec66-18a2-47ce-a8d5-c203f44a4382",
    "canva": "choice_48d0cc7a-1924-4b3c-bf80-ab6a80952736",
    "keynote": "choice_91f3d506-234b-4122-b3f7-4359bfdffc9f",
    "other": "choice_10ae7c6c-95b0-491c-bf84-9c638b237d42",
}

DOCUMENT_TOOL_IDS = {
    "google docs": "choice_bd9a8274-f59f-4ad2-9588-accb09f39b31",
    "microsoft word": "choice_f730e4de-8623-4534-bb8c-3f117fb1eac6",
    "notion": "choice_e852a187-8d3d-420e-8b7c-7d12a1548c0c",
    "other": "choice_afff092a-8597-4b71-a293-339155e2d666",
}

EMAIL_APP_IDS = {
    "gmail": "choice_55185a00-afb5-46e7-88f6-5b8360448d9d",
    "outlook": "choice_bb611e68-1380-4a0a-9c9c-c41c541963ee",
    "other": "choice_d70092b9-4aa3-41eb-b50d-45104ff9a00a",
}

MOST_TIME_IDS = {
    "making a presentation": "choice_35282b08-b34d-42d9-b7ea-5ddce3c563b5",
    "writing an email to a professor or recruite": "choice_83b8ee04-180d-43da-9f28-5de636b5522f",
    "writing an email to a professor or recruiter": "choice_83b8ee04-180d-43da-9f28-5de636b5522f",
    "writing an assignment or report": "choice_153720d8-bf97-47bc-9ccd-86380e4444c5",
}

FIRST_DRAFT_IDS = {
    "start from scratch": "choice_b900eae5-d518-4d2c-bf2a-2c308e0dc426",
    "use a template": "choice_4bae13f7-2b57-41cd-b80e-b08be54512fd",
    "ask an ai chatbot and paste the answer in": "choice_bf4c0511-5091-41e6-9bd4-21ca21e1d191",
    "ask a friend or senior": "choice_da83437b-afd8-4397-95bc-00bc1ddf164e",
    "other": "choice_51cbb3b1-1134-4197-b9d6-de69ad14bd92",
}

USED_AI_WORKSPACE_IDS = {
    "yes, regularly": "choice_bfb87193-b60e-4038-9c8f-17bf0caa6090",
    "tried it once or twice": "choice_78addfa4-4385-4c25-8b55-1f4d20def5ba",
    "didn't know it was possible": "choice_b538dc27-cefc-4f1b-ab60-c45101c03ece",
}

MATRIX_ROWS = ["AI Mode", "Gemini", "Claude", "Copilot", "Meta AI", "ChatGPT", "Perplexity"]
MATRIX_COLS = [
    "very positive",
    "somewhat positive",
    "somewhat negative",
    "very negative",
    "don't know / have not used",
]


def clean_str(val: object) -> str:
    return " ".join(str(val or "").strip().split())


def clean_email(val: object) -> str:
    return "".join(str(val or "").strip().split()).lower()


def load_config(config_path: str | Path | None = None) -> dict:
    path = Path(config_path) if config_path else CONFIG_FILE
    if not path.is_absolute():
        path = BASE_DIR / path
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def resolve_csv_path(config: dict, csv_override: str | Path | None = None) -> Path:
    if csv_override:
        target = Path(csv_override)
        return target if target.is_absolute() else BASE_DIR / target
    return DEFAULT_CSV_FILE


def load_people(config: dict, csv_override: str | Path | None = None) -> list[dict[str, str]]:
    csv_path = resolve_csv_path(config, csv_override)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found at: {csv_path}")

    max_people = int(config.get("run_settings", {}).get("max_people", 0) or 0)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]

    if not rows:
        raise ValueError(f"CSV file is empty: {csv_path}")

    first_row = [c.strip() for c in rows[0]]
    has_header = not any("@" in c for c in first_row)
    people: list[dict[str, str]] = []

    if has_header:
        lower_map = {h.lower(): i for i, h in enumerate(first_row) if h}
        name_idx = next(
            (lower_map[k] for k in ["full name", "name", "student name", "participant name"] if k in lower_map),
            None,
        )
        email_idx = next(
            (
                lower_map[k]
                for k in ["gmail", "email", "email id", "registered gmail id", "your gmail id"]
                if k in lower_map
            ),
            None,
        )
        if name_idx is None or email_idx is None:
            raise ValueError(f"Could not find Name and Email/Gmail columns in {csv_path}")

        for row in rows[1:]:
            name = clean_str(row[name_idx]) if name_idx < len(row) else ""
            email = clean_email(row[email_idx]) if email_idx < len(row) else ""
            if name and "@" in email:
                people.append({"Full Name": name, "Gmail": email})
                if max_people > 0 and len(people) >= max_people:
                    break
    else:
        for row in rows:
            if len(row) < 2:
                continue
            c0, c1 = clean_str(row[0]), clean_str(row[1])
            if "@" in c1:
                name, email = c0, clean_email(c1)
            elif "@" in c0:
                name, email = c1, clean_email(c0)
            else:
                continue
            if name and "@" in email:
                people.append({"Full Name": name, "Gmail": email})
                if max_people > 0 and len(people) >= max_people:
                    break

    if not people:
        raise ValueError(f"No valid Name + Email rows found in {csv_path}")
    return people


def get_submitted_emails() -> set[str]:
    if not LOCK_FILE.exists():
        return set()
    submitted: set[str] = set()
    with LOCK_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            email = clean_email(row.get("Gmail") or row.get("Email") or "")
            if email:
                submitted.add(email)
    return submitted


def save_submitted(index: int, name: str, email: str) -> None:
    file_exists = LOCK_FILE.exists() and LOCK_FILE.stat().st_size > 0
    with LOCK_FILE.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Index", "Full Name", "Gmail", "Timestamp"])
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "Index": index,
                "Full Name": name,
                "Gmail": email,
                "Timestamp": datetime.now().isoformat(),
            }
        )


def safe_click_radio(locator: Locator) -> None:
    locator.scroll_into_view_if_needed()
    try:
        locator.click(force=True)
        if not locator.is_checked():
            locator.check(force=True)
    except Exception:
        locator.check(force=True)


def select_multi_by_id(page: Page, block_id: str, values: list[str]) -> None:
    block = page.locator(f'.tally-block:has([id="{block_id}"])')
    container = block.locator('div[data-sentry-component="MultiCustomSelect"]')
    container.scroll_into_view_if_needed()
    container.click()
    page.wait_for_timeout(250)

    for val in values:
        opt = page.locator(f'[role="option"]:has-text("{val}")').first
        if opt.count() > 0:
            opt.click()
            page.wait_for_timeout(200)

    page.keyboard.press("Escape")
    page.wait_for_timeout(200)


def _pick_radio(page: Page, options: list[str], id_map: dict[str, str], index: int, default_key: str) -> None:
    choice = str(options[(index - 1) % len(options)]).strip().lower() if options else default_key
    rid = id_map.get(choice, id_map[default_key])
    safe_click_radio(page.locator(f'[id="{rid}"]'))


def fill_pre_form(page: Page, name: str, email: str, index: int, config: dict) -> None:
    amb = config.get("ambassador", {})
    form_cfg = config.get("product_understanding_pre", {})

    # 1. Basic fields (December exact input IDs)
    page.locator('[id="ccaf6a1f-cb9a-4e47-94bf-50b6b7121771"]').fill(name)
    page.locator('[id="28253151-101f-4027-bdaf-3bd3073e9bcf"]').fill(email)
    page.locator('[id="5d8c2b60-98a7-4f72-a0fd-bec890c3f7c2"]').fill(str(amb.get("gid", "")))
    page.locator('[id="e4cdf47e-5095-409f-917b-de5ba1051ef5"]').fill(str(amb.get("email", "")))

    # 2. Q1: Which tool do you use most to make presentations?
    _pick_radio(
        page,
        form_cfg.get("presentation_tool_options", ["Google Slides", "PowerPoint", "Canva"]),
        PRESENTATION_TOOL_IDS,
        index,
        "google slides",
    )

    # 3. Q2: Which tool do you use most to write documents?
    _pick_radio(
        page,
        form_cfg.get("document_tool_options", ["Google Docs", "Microsoft Word"]),
        DOCUMENT_TOOL_IDS,
        index,
        "google docs",
    )

    # 4. Q3: Which email app do you use most?
    _pick_radio(
        page,
        form_cfg.get("email_app_options", ["Gmail"]),
        EMAIL_APP_IDS,
        index,
        "gmail",
    )

    # 5. Q4: Which of these takes you the most time?
    _pick_radio(
        page,
        form_cfg.get("most_time_options", ["Making a presentation", "Writing an assignment or report"]),
        MOST_TIME_IDS,
        index,
        "making a presentation",
    )

    # 6. Q5: What do you usually do when you need a first draft?
    _pick_radio(
        page,
        form_cfg.get("first_draft_options", ["Ask an AI chatbot and paste the answer in", "Use a template"]),
        FIRST_DRAFT_IDS,
        index,
        "ask an ai chatbot and paste the answer in",
    )

    # 7. Q6: Have you used AI inside Slides, Gmail or Docs before?
    _pick_radio(
        page,
        form_cfg.get("used_ai_in_workspace_options", ["Tried it once or twice", "Yes, regularly"]),
        USED_AI_WORKSPACE_IDS,
        index,
        "tried it once or twice",
    )

    # 8. Q7: Which of these features have you used before? (Multi-Select)
    features = form_cfg.get(
        "features_used_before",
        ["Help me create in Google Slides", "Help me write in Gmail", "Help me write in Google Docs"],
    )
    if isinstance(features, str):
        features = [features]
    select_multi_by_id(page, "a982a344-02dd-4e3c-af67-dc77f1ac97a8", features)

    # 9. Q8: Confidence scale 1-5
    confidence = str(form_cfg.get("confidence_rating", "5")).strip()
    if confidence not in ("1", "2", "3", "4", "5"):
        confidence = "5"
    safe_click_radio(page.locator(f'[id="number_8d6a54bc-2bf1-45d3-9ebc-03d45447140e_{confidence}"]'))

    # 10. Q9: Perception Matrix (7 rows x 5 cols)
    profiles = form_cfg.get("perception_profiles", [])
    if profiles:
        current_profile = profiles[(index - 1) % len(profiles)]
        for row_idx, tool_name in enumerate(MATRIX_ROWS, start=1):
            rating = str(current_profile.get(tool_name, "Very positive")).strip().lower()
            col_idx = MATRIX_COLS.index(rating) if rating in MATRIX_COLS else 0
            tr = page.locator("table tr").nth(row_idx)
            safe_click_radio(tr.locator('input[type="radio"]').nth(col_idx))


def run_pre_survey(
    config: dict | None = None,
    config_path: str | Path | None = None,
    csv_override: str | Path | None = None,
) -> None:
    cfg = config or load_config(config_path)
    amb = cfg.get("ambassador", {})
    run_cfg = cfg.get("run_settings", {})
    form_url = cfg.get("product_understanding_pre", {}).get(
        "form_url", "https://productunderstandingpre.geministudentambassador.com/"
    )

    start_from = int(run_cfg.get("start_from_person", 1) or 1)
    headless = bool(run_cfg.get("headless", False))
    slow_mo = int(run_cfg.get("slow_mo_ms", 30) or 30)
    max_attempts = int(run_cfg.get("max_attempts", 3) or 3)
    timeout_ms = int(run_cfg.get("page_timeout_ms", 90000) or 90000)

    csv_path = resolve_csv_path(cfg, csv_override)
    people = load_people(cfg, csv_override)
    total = len(people)
    already_submitted = get_submitted_emails()

    print("\n" + "=" * 65)
    print("🚀 GOOGLE AMBASSADOR — PRODUCT UNDERSTANDING (PRE-SURVEY)")
    print(f"📂 Data File  : {csv_path} ({total} participants)")
    print(f"👤 Ambassador : {amb.get('name')} | GID: {amb.get('gid')} | Email: {amb.get('email')}")
    print(f"🔒 Lockfile   : {LOCK_FILE} ({len(already_submitted)} done)")
    print("=" * 65)

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome", headless=headless, slow_mo=slow_mo)
        except Exception:
            browser = playwright.chromium.launch(headless=headless, slow_mo=slow_mo)
        context = browser.new_context(viewport={"width": 1280, "height": 900})

        try:
            for index, person in enumerate(people, start=1):
                name = person["Full Name"]
                email = person["Gmail"]

                if index < start_from:
                    print(f"⏩ [{index}/{total}] Skipping {name} (start_from_person={start_from})")
                    continue
                if email in already_submitted:
                    print(f"⏭️  [{index}/{total}] Already submitted: {name} ({email})")
                    continue

                print(f"\n📝 [{index}/{total}] Filling PRE-SURVEY for: {name} ({email})")
                for attempt in range(1, max_attempts + 1):
                    page = None
                    try:
                        page = context.new_page()
                        page.goto(form_url, wait_until="load", timeout=timeout_ms)
                        page.wait_for_selector("button:has-text('Submit')", timeout=timeout_ms)
                        page.wait_for_timeout(300)

                        fill_pre_form(page, name, email, index, cfg)

                        submit_btn = page.get_by_role("button", name="Submit", exact=False).first
                        submit_btn.scroll_into_view_if_needed()
                        page.wait_for_timeout(200)
                        submit_btn.click()

                        success = False
                        try:
                            submit_btn.wait_for(state="hidden", timeout=20000)
                            success = True
                        except Exception:
                            page.wait_for_timeout(2000)
                            if (
                                submit_btn.is_hidden()
                                or page.locator("text='Thanks for completing this form!'").count() > 0
                            ):
                                success = True

                        if success:
                            save_submitted(index, name, email)
                            already_submitted.add(email)
                            print(f"   ✅ [{index}/{total}] CONFIRMED: {name} ({email})")
                            time.sleep(0.5)
                            break
                        else:
                            print(f"   ⚠️ Attempt {attempt}/{max_attempts}: Confirmation not received, retrying...")
                            time.sleep(1.5)
                    except Exception as ex:
                        if "Target page, context or browser has been closed" in str(ex):
                            print("\n🛑 Browser closed by user. Stopping.")
                            return
                        print(f"   ⚠️ Attempt {attempt}/{max_attempts} failed: {ex}")
                        if attempt < max_attempts:
                            time.sleep(2)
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

    print(f"\n🎉 PRODUCT UNDERSTANDING PRE-SURVEY COMPLETED! Total: {len(get_submitted_emails())}/{total}\n")


if __name__ == "__main__":
    run_pre_survey()
