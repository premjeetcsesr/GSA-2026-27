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
LOCK_FILE = BASE_DIR / "submitted_post.csv"

# December Post-Survey exact radio choice IDs
LEARNED_FEATURE_IDS = {
    "help me create in google slides": "choice_75d747fb-d9b6-417d-93de-5635a6a30657",
    "help me write in gmail": "choice_1b79ae8a-6c2e-4a26-bb39-30b2e7797035",
    "help me write in google docs": "choice_9e3c4e55-dbb4-4ee6-91c5-b359e1f891b4",
    "all of the above": "choice_655ab450-7cc3-4ee6-a81f-8ed677b711ea",
}

KNEW_BEFORE_IDS = {
    "yes, knew and used it": "choice_0b834103-b142-4ea7-b701-19d3a2bd6884",
    "yes, knew but never used it": "choice_657f4061-83c6-41cd-8d72-f310f6eeb66f",
    "no, had no idea": "choice_a9a94171-8db7-44a9-96cb-1bbae147429a",
}

TRIED_REAL_TOPIC_IDS = {
    "yes": "choice_c4ec9a66-819c-4ecf-b705-aa786e81103c",
    "no": "choice_6e261a42-d28a-4be2-9a3a-789c2455f742",
}

MOST_TIME_SAVED_IDS = {
    "making presentations in slides": "choice_8c53e1b8-6167-473b-86f8-d7f02d512064",
    "writing emails in gmail": "choice_4cea3cb7-4da4-48ab-864d-5d514f8390f5",
    "writing documents in docs": "choice_1d3f9a1b-1cda-4e6a-be89-ff2c14c0479e",
}

FUTURE_USE_IDS = {
    "definitely": "choice_68adb84b-50af-4d6d-a2a3-fb63e56cadab",
    "maybe": "choice_dfbf4b10-bd6d-4f6e-abde-6e154adbea9d",
    "probably not": "choice_c9a9f040-3fd7-4f2e-842e-68bc6cb516d8",
}

PREFERRED_WORKFLOW_IDS = {
    "use gemini in slides, gmail or docs": "choice_2722b99e-0dd2-4f83-9ba4-c7eaccc57c1c",
    "start from scratch": "choice_726b53c6-a795-45fb-bb25-ba42441f4776",
    "use a template": "choice_15bfd622-0305-458d-8b22-f7b413aad6f9",
    "ask an ai chatbot and paste the answer in": "choice_f8c47815-7ca1-408f-bba5-34bc2e4c45aa",
    "ask a friend or senior": "choice_0a8d805c-6400-47e3-bc67-2627a203b04c",
    "other": "choice_dbc2080f-2f05-4662-94b9-820d99fb490e",
}

DEMO_MATRIX_ROWS = [
    "Slides: Help me create",
    "Gmail: Help me write",
    "Docs: Help me write",
]
DEMO_MATRIX_COLS = [
    "very useful",
    "useful",
    "somewhat useful",
    "not really useful",
    "not useful at all",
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


def _pick_radio(page: Page, options: list[str], id_map: dict[str, str], index: int, default_key: str) -> None:
    choice = str(options[(index - 1) % len(options)]).strip().lower() if options else default_key
    rid = id_map.get(choice, id_map[default_key])
    safe_click_radio(page.locator(f'[id="{rid}"]'))


def fill_post_form(page: Page, name: str, email: str, index: int, config: dict) -> None:
    amb = config.get("ambassador", {})
    form_cfg = config.get("product_understanding_post", {})

    # 1. Basic fields (December exact input IDs)
    page.locator('[id="da42ddc7-9668-4838-9328-dfca8fb555a0"]').fill(name)
    page.locator('[id="e9faf47b-5ae2-4c22-98bf-5a703d95de14"]').fill(email)
    page.locator('[id="233daa39-4e00-4abd-a897-5fe555f6c3c6"]').fill(str(amb.get("gid", "")))
    page.locator('[id="7b20776b-6f9d-4358-977e-d3808d2ba0c4"]').fill(str(amb.get("email", "")))

    # 2. Q1: Which Gemini in Chrome feature did you learn today?
    _pick_radio(
        page,
        form_cfg.get("learned_feature_options", ["All of the above"]),
        LEARNED_FEATURE_IDS,
        index,
        "all of the above",
    )

    # 3. Q2: Before today, did you know Gemini was built into Slides, Gmail and Docs?
    _pick_radio(
        page,
        form_cfg.get("knew_before_options", ["Yes, knew and used it", "Yes, knew but never used it"]),
        KNEW_BEFORE_IDS,
        index,
        "yes, knew and used it",
    )

    # 4. Q3: Did you try it on a real topic from your own semester?
    tried = str(form_cfg.get("tried_real_topic", "Yes")).strip().lower()
    safe_click_radio(page.locator(f'[id="{TRIED_REAL_TOPIC_IDS.get(tried, TRIED_REAL_TOPIC_IDS["yes"])}"]'))

    # 5. Q4: How useful was each demo for your college work? (3x5 Matrix)
    profiles = form_cfg.get(
        "demo_usefulness_profiles",
        [
            {
                "Slides: Help me create": "Very Useful",
                "Gmail: Help me write": "Very Useful",
                "Docs: Help me write": "Very Useful",
            }
        ],
    )
    current_profile = profiles[(index - 1) % len(profiles)]
    for row_idx, demo_name in enumerate(DEMO_MATRIX_ROWS, start=1):
        rating = str(current_profile.get(demo_name, "Very Useful")).strip().lower()
        col_idx = DEMO_MATRIX_COLS.index(rating) if rating in DEMO_MATRIX_COLS else 0
        tr = page.locator("table tr").nth(row_idx)
        safe_click_radio(tr.locator('input[type="radio"]').nth(col_idx))

    # 6. Q5: Which one would save you the most time?
    _pick_radio(
        page,
        form_cfg.get("most_time_saved_options", ["Making presentations in Slides", "Writing documents in Docs"]),
        MOST_TIME_SAVED_IDS,
        index,
        "making presentations in slides",
    )

    # 7. Q6: Do you think you'll actually use this feature going forward?
    _pick_radio(
        page,
        form_cfg.get("future_use_options", ["Definitely", "Maybe"]),
        FUTURE_USE_IDS,
        index,
        "definitely",
    )

    # 8. Q7: Among the following browsers or apps, which one would you prefer the most?
    _pick_radio(
        page,
        form_cfg.get("preferred_workflow_options", ["Use Gemini in Slides, Gmail or Docs"]),
        PREFERRED_WORKFLOW_IDS,
        index,
        "use gemini in slides, gmail or docs",
    )

    # 9. Q8: Confidence scale 1-5
    confidence = str(form_cfg.get("confidence_rating", "5")).strip()
    if confidence not in ("1", "2", "3", "4", "5"):
        confidence = "5"
    safe_click_radio(page.locator(f'[id="number_838e775e-0a91-4601-9025-a026b4816382_{confidence}"]'))


def run_post_survey(
    config: dict | None = None,
    config_path: str | Path | None = None,
    csv_override: str | Path | None = None,
) -> None:
    cfg = config or load_config(config_path)
    amb = cfg.get("ambassador", {})
    run_cfg = cfg.get("run_settings", {})
    form_url = cfg.get("product_understanding_post", {}).get(
        "form_url", "https://productunderstandingpost.geministudentambassador.com/"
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
    print("🚀 GOOGLE AMBASSADOR — PRODUCT UNDERSTANDING (POST-SURVEY)")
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

                print(f"\n📝 [{index}/{total}] Filling POST-SURVEY for: {name} ({email})")
                for attempt in range(1, max_attempts + 1):
                    page = None
                    try:
                        page = context.new_page()
                        page.goto(form_url, wait_until="load", timeout=timeout_ms)
                        page.wait_for_selector("button:has-text('Submit')", timeout=timeout_ms)
                        page.wait_for_timeout(300)

                        fill_post_form(page, name, email, index, cfg)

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

    print(f"\n🎉 PRODUCT UNDERSTANDING POST-SURVEY COMPLETED! Total: {len(get_submitted_emails())}/{total}\n")


if __name__ == "__main__":
    run_post_survey()
