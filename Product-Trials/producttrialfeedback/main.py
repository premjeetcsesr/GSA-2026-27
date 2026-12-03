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

YEAR_CHOICE_MAP = {
    "1st": "choice_0951b1ff-4e7d-4ee8-9f32-c92b7f53e694",
    "1": "choice_0951b1ff-4e7d-4ee8-9f32-c92b7f53e694",
    "2nd": "choice_6cd470bd-ff5a-4f6c-a3d9-172ef907066b",
    "2": "choice_6cd470bd-ff5a-4f6c-a3d9-172ef907066b",
    "3rd": "choice_7353bbeb-bf60-4f41-a807-09b8a51c901b",
    "3": "choice_7353bbeb-bf60-4f41-a807-09b8a51c901b",
    "4th": "choice_17ed1849-9601-42c9-bee9-84748b97ef7a",
    "4": "choice_17ed1849-9601-42c9-bee9-84748b97ef7a",
    "5th": "choice_9eb3cc53-5ff1-44ee-b312-6451cefba5bf",
    "5": "choice_9eb3cc53-5ff1-44ee-b312-6451cefba5bf",
}

GPA_AWARENESS_MAP = {
    "yes": "choice_70c6b9a9-74c8-479d-aa63-5beb36c01ea3",
    "no": "choice_9d2cbc12-33f7-44c7-8401-0d2f8f88a23e",
}

GPA_REGISTRATION_MAP = {
    "yes": "choice_1b5de9f0-19fb-496a-9a95-623dec0b3b9b",
    "no": "choice_4114f686-4d29-450c-8c57-25f8f8c3167a",
    "planning to register": "choice_f10ecfd0-8307-4297-af8e-b5f33a41ee69",
}

PREFERRED_TOOL_MAP = {
    "gemini": "choice_c287bf26-7ca5-4e1a-8957-094c4667f96e",
    "chatgpt": "choice_90e254df-b4a1-48ea-8775-435166b8dd6c",
    "claude": "choice_6566235b-c26f-4893-b038-30d2331dbdc6",
    "copilot": "choice_c6190158-e756-4140-a1a9-b4d5716bc589",
    "meta ai": "choice_e89dae58-845c-4fa0-a3e6-dfed67e7520d",
    "perplexity": "choice_064034f7-929b-4068-b047-ec6dc39877ca",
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
    max_people = int(config.get("run_settings", {}).get("max_people", 0) or 0)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]

    if not rows:
        raise ValueError(f"CSV file is empty: {csv_path}")

    first_row = [c.strip() for c in rows[0]]
    has_header = not any("@" in c for c in first_row)
    people: list[dict[str, str]] = []

    if has_header:
        headers = first_row
        name_col = _find_col(headers, ["Full Name", "Name", "Student Name", "Participant Name"])
        email_col = _find_col(headers, ["Gmail", "Email", "Email ID", "Email Id", "Registered Gmail ID"])
        phone_col = _find_col(headers, ["Phone Number", "Phone", "Mobile", "Mobile Number"])
        college_col = _find_col(
            headers, ["College/University Name", "College / University Name", "College Name", "College"]
        )
        year_col = _find_col(headers, ["Year of study", "Year of Study", "Year"])
        concept_col = _find_col(headers, ["What is your Game Idea Concept", "Game Idea Concept", "Concept"])
        chat_col = _find_col(
            headers,
            [
                "Share the link to your Gemini chat where you brainstormed your Dream Game",
                "Gemini Brainstorming Link",
                "Gemini Chat Link",
            ],
        )
        doc_col = _find_col(headers, ["Google Document Link", "Google Doc Link", "Doc Link"])
        nano_col = _find_col(headers, ["Nano Banana Generation Link", "Nano Banana Link", "Nano Link"])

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
            chat_link = (clean_str(row_dict.get(chat_col, "")) if chat_col else "") or defaults.get(
                "gemini_chat_link", "https://gemini.google.com/"
            )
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
                    "Game Idea Concept": (clean_str(row_dict.get(concept_col, "")) if concept_col else "")
                    or defaults.get("game_idea_concept", "Vayu-Flow: Streets of Shor"),
                    "Gemini Chat Link": chat_link,
                    "Google Document Link": (clean_str(row_dict.get(doc_col, "")) if doc_col else "")
                    or defaults.get("google_doc_link", "https://docs.google.com/"),
                    "Nano Banana Generation Link": (
                        clean_str(row_dict.get(nano_col, "")) if nano_col else ""
                    )
                    or defaults.get("nano_banana_link", "")
                    or chat_link,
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
            chat_link = defaults.get("gemini_chat_link", "https://gemini.google.com/")
            people.append(
                {
                    "Full Name": name,
                    "Gmail": email,
                    "Phone Number": clean_phone("", idx),
                    "College/University Name": defaults.get("college_name", "Kanpur Institute of Technology"),
                    "Year of study": defaults.get("year_of_study", "2nd year"),
                    "Game Idea Concept": defaults.get("game_idea_concept", "Vayu-Flow: Streets of Shor"),
                    "Gemini Chat Link": chat_link,
                    "Google Document Link": defaults.get("google_doc_link", "https://docs.google.com/"),
                    "Nano Banana Generation Link": defaults.get("nano_banana_link", "") or chat_link,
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

    # 1. Personal Details
    page.locator('[id="76ba9e78-cc3c-4359-aa8a-1c4e6e0b73aa"]').fill(person["Full Name"])
    page.locator('[id="e76f3050-2b05-4031-927e-186e12556f0a"]').fill(person["Gmail"])
    page.locator('[id="1c7251e9-a902-4b61-8e81-9d39d40772fa"]').fill(person["Phone Number"])
    page.locator('[id="8fc5ce3f-8f13-423b-b0a2-433953b42a2e"]').fill(
        person["College/University Name"]
    )

    # 2. Year of Study Radio
    raw_yr = str(person.get("Year of study", "")).lower().replace("year", "").strip()
    choice_id = YEAR_CHOICE_MAP.get(raw_yr, YEAR_CHOICE_MAP["2nd"])
    safe_click_radio(page.locator(f'[id="{choice_id}"]'))

    # 3. Branch / Major, State & City
    select_dropdown_by_id(page, "143da216-5a7e-4cf7-9dcc-d499c1bca832", defaults.get("branch", "Technology"))
    select_dropdown_by_id(page, "14d72cc3-2255-4b3d-95cd-b65918c1937e", defaults.get("state", "Uttar Pradesh"))
    page.locator('[id="329c11f6-1e53-435a-aa68-e82584a2c894"]').fill(defaults.get("city", "Kanpur"))

    # 4. Ambassador Details
    page.locator('[id="65b6f4c3-0e89-483a-b36c-0d94b4d2c8d8"]').fill(str(amb.get("name", "")))
    page.locator('[id="d24fd36a-d49f-4d66-827a-a0f9a9b8809a"]').fill(str(amb.get("email", "")))
    page.locator('[id="92300904-304b-4acc-ae50-38ede9edda86"]').fill(str(amb.get("gid", "")))

    # 5. Textareas
    ta_pairs = [
        ("59aac4c9-4436-406d-a1cd-17ec0f55175b", person["Game Idea Concept"]),
        ("468becef-ca0b-45d5-b697-0e9aa9c82aae", form_cfg.get("nano_prompt", "")),
        ("95b55d95-2404-4a73-a2e8-944e3ce18f8b", form_cfg.get("follow_up_prompts", "not used follow up prompts")),
        ("bdcd2698-a915-484c-85e4-3dfaa126eb2b", form_cfg.get("win", "")),
        ("6fe83245-abbe-4046-821a-68a130529c3d", form_cfg.get("friction", "")),
        ("35e6337d-2341-49c5-b66d-c3a9d906db25", form_cfg.get("the_idea", "")),
        ("f2042a4d-b3cf-4e81-bdcd-6bf3e9dd726d", form_cfg.get("tool_usage", "")),
    ]
    for tid, tval in ta_pairs:
        page.locator(f'[id="{tid}"]').fill(str(tval))

    # 6. Links
    page.locator('[id="6fedf1b5-962d-4769-8927-d24d97f28d0f"]').fill(person["Gemini Chat Link"])
    page.locator('[id="5cbf85c2-9569-468a-be18-38332d18faf3"]').fill(person["Google Document Link"])
    page.locator('[id="9ab87242-dd0c-423a-a7b5-a78984955377"]').fill(person["Nano Banana Generation Link"])

    # 7. Tools You Used Tonight (Multi-select)
    tools_used = form_cfg.get("tools_used", ["Gemini Chat", "Gemini Advanced"])
    if isinstance(tools_used, str):
        tools_used = [tools_used]
    select_multi_by_id(page, "d2533114-2b2a-443f-a5a3-278e36aae6fe", tools_used)

    # 8. GPA Awareness & Registration
    gpa_aware = str(form_cfg.get("gpa_awareness", "Yes")).strip().lower()
    gpa_reg = str(form_cfg.get("gpa_registration", "Yes")).strip().lower()
    safe_click_radio(page.locator(f'[id="{GPA_AWARENESS_MAP.get(gpa_aware, GPA_AWARENESS_MAP["yes"])}"]'))
    safe_click_radio(page.locator(f'[id="{GPA_REGISTRATION_MAP.get(gpa_reg, GPA_REGISTRATION_MAP["yes"])}"]'))

    # 9. Nano Banana Dropdowns
    select_dropdown_by_id(
        page, "172fa636-4579-49bf-93c2-fb9e01209fa1", form_cfg.get("nano_used_before", "Never heard of it")
    )
    select_dropdown_by_id(
        page, "2fdaddb3-6ff8-4bc3-a0f1-35818399ff62", form_cfg.get("first_output_usability", "Worked well right away")
    )
    select_dropdown_by_id(
        page, "f27c1286-7444-41a1-924d-ee899ef5f0b6", form_cfg.get("iterations", "1–2")
    )

    # 10. Perception Matrix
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

    # 12. Star Ratings
    stars = form_cfg.get("star_ratings", [5, 5, 10])
    r1 = max(1, min(5, int(stars[0]))) if len(stars) > 0 else 5
    r2 = max(1, min(5, int(stars[1]))) if len(stars) > 1 else 5
    r3 = max(1, min(10, int(stars[2]))) if len(stars) > 2 else 10
    safe_click_radio(page.locator(f'[id="star_7267e950-c3d8-4911-9136-9e2899992ba3_{r1}"]'))
    safe_click_radio(page.locator(f'[id="star_b707a1e9-22fb-4d2c-a4d6-4e71ed65c976_{r2}"]'))
    safe_click_radio(page.locator(f'[id="star_3d9313c2-474b-4c6f-bc8b-c489405affc0_{r3}"]'))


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
    print("🚀 GOOGLE AMBASSADOR — PRODUCT TRIAL (PARTICIPANT FEEDBACK)")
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
