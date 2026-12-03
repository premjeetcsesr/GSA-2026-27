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


def safe_check_box(locator: Locator) -> None:
    locator.scroll_into_view_if_needed()
    if not locator.is_checked():
        try:
            locator.click(force=True)
            if not locator.is_checked():
                locator.check(force=True)
        except Exception:
            locator.check(force=True)


def fill_post_form(page: Page, name: str, email: str, index: int, config: dict) -> None:
    amb = config.get("ambassador", {})
    form_cfg = config.get("product_understanding_post", {})

    know_opts = form_cfg.get(
        "know_feature_options",
        ["Yes, knew and used it", "Yes, knew but never used it", "Yes, knew and used it"],
    )
    useful_part_opts = form_cfg.get(
        "useful_part_options", ["All of the above", "Interactive Learning", "Diagnostic Quizzes"]
    )
    useful_exam_opts = form_cfg.get(
        "useful_exam_options", ["Very useful", "Very useful", "Somewhat useful"]
    )
    future_use_opts = form_cfg.get("future_use_options", ["Definitely", "Definitely", "Maybe"])
    preferred_tool = form_cfg.get("preferred_tool_for_notes", "Google Gemini")
    confidence = str(form_cfg.get("confidence_rating", "5"))

    # 1. Basic fields
    page.get_by_label("Name", exact=False).first.fill(name)
    page.get_by_label("Your Gmail Id", exact=False).first.fill(email)
    page.get_by_label("Ambassador's GID", exact=False).first.fill(str(amb.get("gid", "")))
    page.get_by_label("Ambassador's Gmail ID", exact=False).first.fill(str(amb.get("email", "")))

    # 2. Q1
    q1 = know_opts[(index - 1) % len(know_opts)]
    g1 = page.get_by_role("group", name="Before today, did you know", exact=False)
    safe_click_radio(g1.get_by_role("radio", name=q1, exact=False).first)

    # 3. Q2
    q2 = useful_part_opts[(index - 1) % len(useful_part_opts)]
    g2 = page.get_by_role("group", name="Which part of Study Notebooks", exact=False)
    safe_click_radio(g2.get_by_role("radio", name=q2, exact=False).first)

    # 4. Q3
    q3 = useful_exam_opts[(index - 1) % len(useful_exam_opts)]
    g3 = page.get_by_role("group", name="How useful would Study Notebooks be", exact=False)
    safe_click_radio(g3.get_by_role("radio", name=q3, exact=False).first)

    # 5. Q4
    q4 = future_use_opts[(index - 1) % len(future_use_opts)]
    g4 = page.get_by_role("group", name="Do you think you'll actually use", exact=False)
    safe_click_radio(g4.get_by_role("radio", name=q4, exact=False).first)

    # 6. Preferred tool for organizing notes (checkbox)
    pref_group = page.get_by_role("group", name="Among the following AI tools", exact=False)
    safe_check_box(pref_group.get_by_role("checkbox", name=preferred_tool, exact=False).first)

    # 7. Confidence scale
    safe_click_radio(page.locator(f"input[type='radio'][value='{confidence}']").first)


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
                        page.goto(form_url, wait_until="commit", timeout=timeout_ms)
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
