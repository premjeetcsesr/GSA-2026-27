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
TRIALS_DIR = BASE_DIR.parent
CONFIG_FILE = TRIALS_DIR / "config.json"
DEFAULT_CSV_FILE = BASE_DIR / "response.csv"
LOCK_FILE = BASE_DIR / "submitted_feedback.csv"

# December Product Trial Feedback exact radio IDs
YEAR_CHOICE_MAP = {
    "1st": "choice_64d4d436-701c-492a-ba1d-f790806e7f99",
    "1": "choice_64d4d436-701c-492a-ba1d-f790806e7f99",
    "2nd": "choice_5f65dc69-0f54-43fa-9126-2691883cd100",
    "2": "choice_5f65dc69-0f54-43fa-9126-2691883cd100",
    "3rd": "choice_57e15ade-ef2e-4aea-8eed-aa673a69aac8",
    "3": "choice_57e15ade-ef2e-4aea-8eed-aa673a69aac8",
    "4th": "choice_96a7ea1c-3eec-44dc-9429-733579c1f74d",
    "4": "choice_96a7ea1c-3eec-44dc-9429-733579c1f74d",
    "5th": "choice_4fb38028-78ea-41dc-a7ee-57ec53db1ea4",
    "5": "choice_4fb38028-78ea-41dc-a7ee-57ec53db1ea4",
}

PREFERRED_TOOL_MAP = {
    "gemini": "choice_9e8cc4ca-2582-4a87-8e42-8c12538d5292",
    "chatgpt": "choice_6f18b279-e82e-43ae-ab33-c8f08df1a28a",
    "claude": "choice_9a25dde0-89d7-4de3-8a27-a5f05f93dde6",
    "copilot": "choice_944cdb02-5d84-4088-9920-2e7bc8a00a2f",
    "meta ai": "choice_ee7bb5db-687a-4b9f-a2ec-de518cf0556a",
    "perplexity": "choice_8bbdc011-6aed-4865-bab9-5305301b12f6",
}


def clean_str(val: object) -> str:
    return " ".join(str(val or "").strip().split())


def clean_email(val: object) -> str:
    return "".join(str(val or "").strip().split()).lower()


def clean_phone(val: object, fallback_idx: int) -> str:
    digits = "".join(ch for ch in str(val or "") if ch.isdigit())
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[-10:]
    if len(digits) < 10:
        return f"98765{10000 + fallback_idx}"
    return digits[-10:]


def load_config(config_path: str | Path | None = None) -> dict:
    path = Path(config_path) if config_path else CONFIG_FILE
    if not path.is_absolute():
        path = TRIALS_DIR / path
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def resolve_csv_path(config: dict, csv_override: str | Path | None = None) -> Path:
    if csv_override:
        target = Path(csv_override)
        return target if target.is_absolute() else BASE_DIR / target
    return DEFAULT_CSV_FILE


def _find_col(headers: list[str], candidates: list[str]) -> str | None:
    lower_map = {h.strip().lower(): h for h in headers if h}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def load_people(config: dict, csv_override: str | Path | None = None) -> list[dict[str, str]]:
    csv_path = resolve_csv_path(config, csv_override)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found at: {csv_path}")

    defaults = config.get("defaults", {})
    form_cfg = config.get("product_trial_feedback", {})
    max_people = int(config.get("run_settings", {}).get("max_people", 0) or 0)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]

    if not rows:
        raise ValueError(f"CSV file is empty: {csv_path}")

    first_row = [c.strip() for c in rows[0]]
    has_header = not any("@" in c for c in first_row)
    people: list[dict[str, str]] = []

    fixed_chat = form_cfg.get("gemini_2027_chat_link", "https://gemini.google.com/app/a4003e6a47222842")

    if has_header:
        headers = first_row
        name_col = _find_col(headers, ["Full Name", "Name", "Student Name", "Participant Name"])
        email_col = _find_col(headers, ["Gmail", "Email", "Email ID", "Email Id", "Registered Gmail ID"])
        phone_col = _find_col(headers, ["Phone Number", "Phone", "Mobile", "Mobile Number"])
        college_col = _find_col(
            headers, ["College/University Name", "College / University Name", "College Name", "College"]
        )
        year_col = _find_col(headers, ["Year of study", "Year of Study", "Year"])
        doc_col = _find_col(headers, ["Google Document Link", "Google Doc Link", "Doc Link"])
        nano_col = _find_col(headers, ["Nano Banana Generation Link", "Nano Banana Link", "Nano Link"])
        lyria_col = _find_col(headers, ["Your Lyria Track Link", "Lyria Track Link", "Lyria Link"])

        if not name_col or not email_col:
            raise ValueError(f"Could not find Name and Email/Gmail columns in {csv_path}")

        for raw_row in rows[1:]:
            row_dict = {
                headers[i]: (raw_row[i].strip() if i < len(raw_row) else "")
                for i in range(len(headers))
            }
            name = clean_str(row_dict.get(name_col, ""))
            email = clean_email(row_dict.get(email_col, ""))
            if not name or "@" not in email:
                continue

            idx = len(people)
            people.append(
                {
                    "Full Name": name,
                    "Gmail": email,
                    "Phone Number": clean_phone(row_dict.get(phone_col, "") if phone_col else "", idx),
                    "College/University Name": (
                        clean_str(row_dict.get(college_col, "")) if college_col else ""
                    )
                    or defaults.get("college_name", "Kanpur Institute of Technology"),
                    "Year of study": (clean_str(row_dict.get(year_col, "")) if year_col else "")
                    or defaults.get("year_of_study", "2nd year"),
                    "Google Document Link": (clean_str(row_dict.get(doc_col, "")) if doc_col else "")
                    or defaults.get("google_doc_link", "https://docs.google.com/"),
                    "Nano Banana Generation Link": (
                        clean_str(row_dict.get(nano_col, "")) if nano_col else ""
                    )
                    or defaults.get("nano_banana_link", "")
                    or fixed_chat,
                    "Lyria Track Link": (
                        clean_str(row_dict.get(lyria_col, "")) if lyria_col else ""
                    )
                    or defaults.get("lyria_track_link", "")
                    or fixed_chat,
                }
            )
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
            if not name or "@" not in email:
                continue
            idx = len(people)
            people.append(
                {
                    "Full Name": name,
                    "Gmail": email,
                    "Phone Number": clean_phone("", idx),
                    "College/University Name": defaults.get("college_name", "Kanpur Institute of Technology"),
                    "Year of study": defaults.get("year_of_study", "2nd year"),
                    "Google Document Link": defaults.get("google_doc_link", "https://docs.google.com/"),
                    "Nano Banana Generation Link": defaults.get("nano_banana_link", "") or fixed_chat,
                    "Lyria Track Link": defaults.get("lyria_track_link", "") or fixed_chat,
                }
            )
            if max_people > 0 and len(people) >= max_people:
                break

    if not people:
        raise ValueError(f"No valid participant rows found in {csv_path}")
    return people


def load_submitted_emails() -> set[str]:
    if not LOCK_FILE.exists():
        return set()
    submitted: set[str] = set()
    try:
        with LOCK_FILE.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.reader(f):
                if row and row[0].strip() and row[0].strip().lower() not in ("email", "gmail"):
                    submitted.add(clean_email(row[0]))
    except Exception as exc:
        print(f"⚠️ Warning loading lockfile: {exc}")
    return submitted


def record_submission(email: str, name: str) -> None:
    file_exists = LOCK_FILE.exists() and LOCK_FILE.stat().st_size > 0
    with LOCK_FILE.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Email", "Name", "Timestamp"])
        writer.writerow([clean_email(email), clean_str(name), datetime.now().isoformat()])


def safe_click_radio(locator: Locator) -> None:
    locator.scroll_into_view_if_needed()
    try:
        locator.click(force=True)
        if not locator.is_checked():
            locator.check(force=True)
    except Exception:
        locator.check(force=True)


def select_dropdown_by_id(page: Page, input_id: str, text: str) -> None:
    inp = page.locator(f'[id="{input_id}"]').first
    inp.scroll_into_view_if_needed()
    inp.click()
    page.wait_for_timeout(200)

    search_inp = page.get_by_placeholder("Find an option")
    if search_inp.count() > 0 and search_inp.first.is_visible():
        search_inp.first.fill(text)
    else:
        inp.fill(text)
    page.wait_for_timeout(200)

    opt = page.locator(f'[role="option"]:has-text("{text}")').first
    if opt.count() > 0:
        opt.click()
    page.wait_for_timeout(200)
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)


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


def fill_person(page: Page, person: dict[str, str], index: int, config: dict) -> None:
    amb = config.get("ambassador", {})
    defaults = config.get("defaults", {})
    form_cfg = config.get("product_trial_feedback", {})

    # 1. 👤 Your Details
    page.locator('[id="145f3467-8249-4ed9-9927-522e1942177a"]').fill(person["Full Name"])
    page.locator('[id="cd91b330-b6fc-421c-b8f7-943710f6c03d"]').fill(person["Gmail"])
    page.locator('[id="c9a2d7e2-d055-4a1e-9a6d-8111c7a4677e"]').fill(person["Phone Number"])
    page.locator('[id="ce923a61-dfd1-4a2c-a0cb-4e98a4ca1010"]').fill(person["College/University Name"])

    # 2. Year of Study Radio
    raw_yr = str(person.get("Year of study", "")).lower().replace("year", "").strip()
    choice_id = YEAR_CHOICE_MAP.get(raw_yr, YEAR_CHOICE_MAP["2nd"])
    safe_click_radio(page.locator(f'[id="{choice_id}"]'))

    # 3. Branch / Major, State & City
    select_dropdown_by_id(page, "420c3f71-ba5d-4efa-a719-ac57e926ac65", defaults.get("branch", "Technology"))
    select_dropdown_by_id(page, "ddd9c8d4-270b-461d-8ff1-18dcbf011675", defaults.get("state", "Uttar Pradesh"))
    page.locator('[id="9568fff4-8865-4921-b084-72f17a622f3c"]').fill(defaults.get("city", "Kanpur"))

    # 4. 🎓 Ambassador Details
    page.locator('[id="4c709ded-3fc8-4f66-8c54-e83def31b71f"]').fill(str(amb.get("name", "")))
    page.locator('[id="1dad6f3b-62a6-401f-a14d-6fcb77ab20d6"]').fill(str(amb.get("email", "")))
    page.locator('[id="caf81d3f-9497-4867-bf58-5ce43882eb54"]').fill(str(amb.get("gid", "")))

    # 5. 📌 Your 2027 Plan (FIXED from config.json for all participants)
    plan_areas = form_cfg.get("plan_2027_areas", ["Study"])
    if isinstance(plan_areas, str):
        plan_areas = [plan_areas]
    select_multi_by_id(page, "78bbd68e-2dee-427a-9eee-3e8e0ceece04", plan_areas)

    page.locator('[id="380a5cf6-3be2-4f4d-9d2a-f6c5d5aca94d"]').fill(
        str(form_cfg.get("plan_2027_motto", "Dream Big. Plan Smart. Stay Consistent. Achieve More."))
    )
    page.locator('[id="87633efd-46d1-452f-aae5-c7c27ccdc0c3"]').fill(
        str(form_cfg.get("plan_2027_description", ""))
    )
    page.locator('[id="317e1e37-6571-448c-ac27-544b5ceb12c3"]').fill(
        str(form_cfg.get("gemini_2027_chat_link", "https://gemini.google.com/app/a4003e6a47222842"))
    )

    # 6. Google Doc, Nano Banana & Lyria Prompts + Links
    page.locator('[id="8c4937ab-0815-4280-b522-8e0c19563952"]').fill(person["Google Document Link"])
    page.locator('[id="42889cde-31b1-44b9-abb9-864fc3579db5"]').fill(str(form_cfg.get("nano_prompt", "")))
    page.locator('[id="34a4cfe6-26f8-4010-8271-d73aa9801264"]').fill(person["Nano Banana Generation Link"])
    page.locator('[id="29d13544-9753-4d22-bd85-d49669bedd8d"]').fill(str(form_cfg.get("follow_up_prompts", "")))
    page.locator('[id="6e0d96c1-1db1-4d9d-8c45-cee956e9e4e0"]').fill(str(form_cfg.get("lyria_prompt", "")))
    page.locator('[id="bc09f4c2-8ad7-4072-993d-aaf3d7479b28"]').fill(person["Lyria Track Link"])

    # 7. Build Reflections
    page.locator('[id="a35da5e0-1f49-4d4e-90c7-ab6736997db1"]').fill(str(form_cfg.get("win", "")))
    page.locator('[id="744071dd-8b22-4a97-91c0-c14f39270867"]').fill(str(form_cfg.get("friction", "")))
    page.locator('[id="5ad34402-0695-4569-8c90-ca909fc52142"]').fill(str(form_cfg.get("the_idea", "")))

    # 8. 🔗 Tools You Used Tonight (Multi-select + Textarea)
    tools_used = form_cfg.get("tools_used", ["Gemini Chat", "Gemini Advanced", "Lyria"])
    if isinstance(tools_used, str):
        tools_used = [tools_used]
    select_multi_by_id(page, "e97c0e42-b9fd-412f-bec3-0ddb2e30173e", tools_used)
    page.locator('[id="1b41422a-9605-42dd-8d88-e8121b317398"]').fill(str(form_cfg.get("tool_usage", "")))

    # 9. 🔬 Nano Banana & Lyria Deep Dive (6 Dropdowns)
    select_dropdown_by_id(
        page, "c1befae3-2a3b-4992-bfff-95cd7da4eaa1", form_cfg.get("nano_used_before", "Never heard of it")
    )
    select_dropdown_by_id(
        page, "b8446dc9-c133-49f7-a4c0-2dc649f0bda7", form_cfg.get("lyria_used_before", "Never heard of it")
    )
    select_dropdown_by_id(
        page,
        "b24ca0dd-bf94-4cec-a9aa-115fd2f1ddc4",
        form_cfg.get("nano_first_output_usability", "Worked well right away"),
    )
    select_dropdown_by_id(
        page,
        "abd107d6-531b-40d0-ad94-d9629b8248bc",
        form_cfg.get("lyria_first_output_usability", "Worked well right away"),
    )
    select_dropdown_by_id(
        page, "307794d4-2541-43ff-9550-8deea0e3a70e", form_cfg.get("nano_iterations", "1–2")
    )
    select_dropdown_by_id(
        page, "6af75020-b9d2-4c82-a47a-96f7709bab43", form_cfg.get("lyria_iterations", "1–2")
    )

    # 10. Perception Matrix (6x4)
    profiles = form_cfg.get("perception_profiles", [[0, 0, 1, 1, 2, 0], [0, 1, 1, 1, 3, 1], [0, 0, 0, 1, 2, 1]])
    profile = profiles[(index - 1) % len(profiles)]
    for row_idx, col_idx in enumerate(profile, start=1):
        tr = page.locator("table tr").nth(row_idx)
        safe_click_radio(tr.locator('input[type="radio"]').nth(int(col_idx)))

    # 11. Preferred Tool
    preferred_tools = form_cfg.get("preferred_tools", ["Gemini", "ChatGPT"])
    pref_name = str(preferred_tools[(index - 1) % len(preferred_tools)]).strip().lower()
    pref_id = PREFERRED_TOOL_MAP.get(pref_name, PREFERRED_TOOL_MAP["gemini"])
    safe_click_radio(page.locator(f'[id="{pref_id}"]'))

    # 12. 📊 Star Ratings (5, 5, 10)
    stars = form_cfg.get("star_ratings", [5, 5, 10])
    r1 = max(1, min(5, int(stars[0]))) if len(stars) > 0 else 5
    r2 = max(1, min(5, int(stars[1]))) if len(stars) > 1 else 5
    r3 = max(1, min(10, int(stars[2]))) if len(stars) > 2 else 10
    safe_click_radio(page.locator(f'[id="star_972a63cc-b1b7-4572-a614-55c87a224b47_{r1}"]'))
    safe_click_radio(page.locator(f'[id="star_ba459f7f-1fb6-41b4-bc5c-8b9ca228d8d1_{r2}"]'))
    safe_click_radio(page.locator(f'[id="star_69585eef-0aa9-448f-9f26-a54a30823d9e_{r3}"]'))


def submit_people(
    config: dict | None = None,
    config_path: str | Path | None = None,
    csv_override: str | Path | None = None,
) -> None:
    cfg = config or load_config(config_path)
    amb = cfg.get("ambassador", {})
    run_cfg = cfg.get("run_settings", {})
    form_url = cfg.get("product_trial_feedback", {}).get(
        "form_url", "https://producttrialfeedback.geministudentambassador.com/"
    )

    start_from = int(run_cfg.get("start_from_person", 1) or 1)
    headless = bool(run_cfg.get("headless", False))
    slow_mo = int(run_cfg.get("slow_mo_ms", 20) or 20)
    max_attempts = int(run_cfg.get("max_attempts", 3) or 3)
    timeout_ms = int(run_cfg.get("page_timeout_ms", 90000) or 90000)

    csv_path = resolve_csv_path(cfg, csv_override)
    people = load_people(cfg, csv_override)
    total = len(people)
    submitted_emails = load_submitted_emails()

    print("\n" + "=" * 65)
    print("🚀 GOOGLE AMBASSADOR — PRODUCT TRIAL (DECEMBER FEEDBACK)")
    print(f"📂 Data File  : {csv_path} ({total} participants)")
    print(f"👤 Ambassador : {amb.get('name')} | GID: {amb.get('gid')} | Email: {amb.get('email')}")
    print(f"🔒 Lockfile   : {LOCK_FILE} ({len(submitted_emails)} done)")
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
                if email in submitted_emails:
                    print(f"⏭️  [{index}/{total}] Already submitted: {name} ({email})")
                    continue

                print(f"\n📝 [{index}/{total}] Submitting: {name} ({email})...")
                success = False
                for attempt in range(1, max_attempts + 1):
                    page = None
                    try:
                        page = context.new_page()
                        page.goto(form_url, wait_until="load", timeout=timeout_ms)
                        page.wait_for_selector("button:has-text('Submit')", timeout=timeout_ms)
                        page.wait_for_timeout(300)

                        fill_person(page, person, index, cfg)

                        submit_btn = page.get_by_role("button", name="Submit", exact=False).first
                        submit_btn.scroll_into_view_if_needed()
                        submit_btn.click()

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
                            record_submission(email, name)
                            submitted_emails.add(email)
                            print(f"   ✅ [{index}/{total}] CONFIRMED: {name}")
                            page.wait_for_timeout(500)
                            break
                        else:
                            print(f"   ⚠️ Attempt {attempt}/{max_attempts}: Confirmation not received, retrying...")
                            time.sleep(1.5)
                    except Exception as ex:
                        if "Target page, context or browser has been closed" in str(ex):
                            print("\n🛑 Browser closed by user. Stopping.")
                            return
                        print(f"   ⚠️ Attempt {attempt}/{max_attempts} error: {ex}")
                        if attempt < max_attempts:
                            time.sleep(2)
                    finally:
                        if page:
                            try:
                                page.close()
                            except Exception:
                                pass

                if not success:
                    print(f"   ❌ [{index}/{total}] FAILED after {max_attempts} attempts: {name} ({email})")
        finally:
            try:
                context.close()
                browser.close()
            except Exception:
                pass

    print(f"\n🎉 PRODUCT TRIAL FEEDBACK COMPLETED! Total: {len(load_submitted_emails())}/{total}\n")


if __name__ == "__main__":
    submit_people()
