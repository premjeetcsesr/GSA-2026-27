import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from post import run_post_survey
from pre import load_config, run_pre_survey


def main() -> None:
    cfg = load_config()
    amb = cfg.get("ambassador", {})
    print("=" * 65)
    print("🎯 GOOGLE AMBASSADOR — PRODUCT UNDERSTANDING AUTOMATION")
    print(f"👤 Ambassador: {amb.get('name')} | GID: {amb.get('gid')} | Email: {amb.get('email')}")
    print("=" * 65)
    print("1. Run PRE-Survey")
    print("2. Run POST-Survey")
    print("3. Run BOTH (PRE -> POST)")
    print("=" * 65)

    choice = input("Enter choice (1, 2, or 3) [Default 1]: ").strip() or "1"
    try:
        if choice == "1":
            run_pre_survey(config=cfg)
        elif choice == "2":
            run_post_survey(config=cfg)
        elif choice == "3":
            run_pre_survey(config=cfg)
            run_post_survey(config=cfg)
        else:
            print("Invalid choice. Exiting.")
    except (FileNotFoundError, ValueError) as exc:
        print(f"\n⚠️ {exc}")
        print("👉 Please add at least one 'Full Name,Gmail' row inside product-understanding/people.csv and re-run.")


if __name__ == "__main__":
    main()
