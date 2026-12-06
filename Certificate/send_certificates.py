import argparse
import csv
import functools
import html
import json
import mimetypes
import re
import smtplib
import ssl
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
print = functools.partial(print, flush=True)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_FILE = BASE_DIR / "config.json"


# ============================================================
# HELPERS: CONFIG, CSV & LOCKFILE
# ============================================================
def clean_str(val: object) -> str:
    return " ".join(str(val or "").strip().split())


def clean_email(val: object) -> str:
    return "".join(str(val or "").strip().split()).lower()


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", clean_str(name)).strip("_")
    return cleaned or "participant"


def load_config(config_path: str | Path | None = None) -> dict:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_FILE
    if not path.is_absolute():
        path = BASE_DIR / path
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def resolve_path(rel_or_abs: str | Path) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else BASE_DIR / p


def load_participants(config: dict, csv_override: str | Path | None = None) -> list[dict[str, str]]:
    data_cfg = config.get("data", {})
    csv_path = resolve_path(csv_override or data_cfg.get("csv_file", "participants.csv"))
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    max_people = int(data_cfg.get("max_people", 0) or 0)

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
            (
                lower_map[k]
                for k in ["full name", "name", "student name", "participant name"]
                if k in lower_map
            ),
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
            raise ValueError(
                f"Could not find Name and Email/Gmail columns in {csv_path}. Headers: {first_row}"
            )

        for row in rows[1:]:
            name = clean_str(row[name_idx]) if name_idx < len(row) else ""
            email = clean_email(row[email_idx]) if email_idx < len(row) else ""
            if name and "@" in email:
                people.append({"Full Name": name, "Email": email})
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
                people.append({"Full Name": name, "Email": email})
                if max_people > 0 and len(people) >= max_people:
                    break

    if not people:
        raise ValueError(f"No valid Name + Email rows found in {csv_path}")
    return people


def load_sent_emails(log_path: Path) -> set[str]:
    if not log_path.exists():
        return set()
    sent: set[str] = set()
    with log_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            email = clean_email(row.get("Email") or row.get("Gmail") or "")
            if email:
                sent.add(email)
    return sent


def record_sent(log_path: Path, index: int, name: str, email: str, cert_file: str) -> None:
    file_exists = log_path.exists() and log_path.stat().st_size > 0
    with log_path.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Index", "Full Name", "Email", "Certificate", "Timestamp"])
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "Index": index,
                "Full Name": name,
                "Email": email,
                "Certificate": cert_file,
                "Timestamp": datetime.now().isoformat(),
            }
        )


# ============================================================
# CERTIFICATE GENERATOR (PILLOW)
# ============================================================
def load_font(font_name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        BASE_DIR / font_name,
        BASE_DIR / "fonts" / font_name,
        Path(font_name),
        Path(r"C:\Windows\Fonts") / font_name,
        Path(r"C:\Windows\Fonts\segoeuib.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for path in candidates:
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_fitted_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    center_x: int,
    bottom_y: int,
    max_width: int,
    font_file: str,
    start_size: int,
    min_size: int,
    color: str,
) -> None:
    """Draw horizontally centered text sitting cleanly above bottom_y, auto-shrinking if too wide."""
    size = start_size
    font = load_font(font_file, size)
    while size > min_size:
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        if text_w <= max_width:
            break
        size -= 2
        font = load_font(font_file, size)

    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = int(center_x - text_w / 2 - bbox[0])
    y = int(bottom_y - text_h - bbox[1])
    draw.text((x, y), text, font=font, fill=color)


def paste_signature_image(
    base_img: Image.Image,
    sig_path: Path,
    center_x: int,
    bottom_y: int,
    max_w: int,
    max_h: int,
    remove_white_bg: bool = True,
) -> None:
    """Paste an optional PNG/JPG signature image centered above the signature line."""
    sig = Image.open(sig_path).convert("RGBA")
    if remove_white_bg:
        pixels = sig.getdata()
        new_pixels = []
        for r, g, b, a in pixels:
            if r > 235 and g > 235 and b > 235:
                new_pixels.append((255, 255, 255, 0))
            else:
                new_pixels.append((r, g, b, a))
        sig.putdata(new_pixels)

    # Trim transparent margins
    bbox = sig.getbbox()
    if bbox:
        sig = sig.crop(bbox)

    scale = min(max_w / max(1, sig.width), max_h / max(1, sig.height))
    new_w = max(1, int(sig.width * scale))
    new_h = max(1, int(sig.height * scale))
    sig = sig.resize((new_w, new_h), Image.Resampling.LANCZOS)

    paste_x = int(center_x - new_w / 2)
    paste_y = int(bottom_y - new_h)
    base_img.paste(sig, (paste_x, paste_y), sig)


def generate_certificate(
    participant_name: str,
    config: dict,
    filename_prefix: str | None = None,
) -> list[Path]:
    """Generate personalized certificate image/PDF and return list of created file paths."""
    cert_cfg = config.get("certificate", {})
    template_path = resolve_path(cert_cfg.get("template_file", "certificate_template.jpg"))
    if not template_path.exists():
        raise FileNotFoundError(f"Certificate template image not found: {template_path}")

    output_dir = resolve_path(cert_cfg.get("output_dir", "output"))
    output_dir.mkdir(parents=True, exist_ok=True)

    img = Image.open(template_path).convert("RGBA")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    layout = cert_cfg.get("layout", {})

    # 1. Participant Name (dynamic from CSV)
    name_cfg = layout.get("name", {})
    draw_fitted_centered_text(
        draw=draw,
        text=clean_str(participant_name),
        center_x=int(w * float(name_cfg.get("x_pct", 0.50))),
        bottom_y=int(h * float(name_cfg.get("y_pct", 0.525))),
        max_width=int(w * float(name_cfg.get("max_width_pct", 0.54))),
        font_file=name_cfg.get("font_file", "georgiab.ttf"),
        start_size=int(name_cfg.get("font_size", 42)),
        min_size=int(name_cfg.get("min_font_size", 22)),
        color=name_cfg.get("color", "#1A1A1A"),
    )

    # 2. Fixed Date (same for all)
    date_text = clean_str(cert_cfg.get("date", ""))
    if date_text:
        date_cfg = layout.get("date", {})
        draw_fitted_centered_text(
            draw=draw,
            text=date_text,
            center_x=int(w * float(date_cfg.get("x_pct", 0.1836))),
            bottom_y=int(h * float(date_cfg.get("y_pct", 0.842))),
            max_width=int(w * float(date_cfg.get("max_width_pct", 0.16))),
            font_file=date_cfg.get("font_file", "segoeuib.ttf"),
            start_size=int(date_cfg.get("font_size", 20)),
            min_size=int(date_cfg.get("min_font_size", 12)),
            color=date_cfg.get("color", "#202124"),
        )

    # 3. Fixed Signature (image if provided, otherwise stylish script text)
    sig_cfg = layout.get("signature", {})
    sig_img_val = clean_str(cert_cfg.get("signature_image", ""))
    sig_text = clean_str(cert_cfg.get("signature_text", ""))
    sig_x = int(w * float(sig_cfg.get("x_pct", 0.8154)))
    sig_y = int(h * float(sig_cfg.get("y_pct", 0.842)))
    sig_max_w = int(w * float(sig_cfg.get("max_width_pct", 0.17)))
    sig_max_h = int(h * float(sig_cfg.get("max_height_pct", 0.085)))

    if sig_img_val and resolve_path(sig_img_val).exists():
        paste_signature_image(
            base_img=img,
            sig_path=resolve_path(sig_img_val),
            center_x=sig_x,
            bottom_y=sig_y,
            max_w=sig_max_w,
            max_h=sig_max_h,
            remove_white_bg=bool(cert_cfg.get("remove_signature_white_bg", True)),
        )
    elif sig_text:
        draw_fitted_centered_text(
            draw=draw,
            text=sig_text,
            center_x=sig_x,
            bottom_y=sig_y,
            max_width=sig_max_w,
            font_file=sig_cfg.get("font_file", "BRUSHSCI.TTF"),
            start_size=int(sig_cfg.get("font_size", 34)),
            min_size=int(sig_cfg.get("min_font_size", 18)),
            color=sig_cfg.get("color", "#0F2B5B"),
        )

    rgb_img = img.convert("RGB")
    stem = filename_prefix or f"{safe_filename(participant_name)}_Certificate"
    fmt = str(cert_cfg.get("attachment_format", "pdf")).strip().lower()

    created: list[Path] = []
    if fmt in ("png", "both"):
        png_path = output_dir / f"{stem}.png"
        rgb_img.save(png_path, format="PNG", optimize=True)
        created.append(png_path)
    if fmt in ("pdf", "both") or not created:
        pdf_path = output_dir / f"{stem}.pdf"
        rgb_img.save(pdf_path, format="PDF", resolution=150.0)
        created.append(pdf_path)

    return created


# ============================================================
# EMAIL SENDING ENGINE (GMAIL SMTP SSL)
# ============================================================
def build_email_message(
    recipient_name: str,
    recipient_email: str,
    attachments: list[Path],
    email_cfg: dict,
) -> EmailMessage:
    sender_email = clean_email(email_cfg.get("sender_email", ""))
    sender_name = clean_str(email_cfg.get("sender_name", ""))
    subject = str(email_cfg.get("subject", "Certificate of Participation")).format(name=recipient_name)
    body_text = str(
        email_cfg.get(
            "body_text",
            "Dear {name},\n\nPlease find your Certificate of Participation attached.\n\nBest regards,",
        )
    ).format(name=recipient_name)

    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = recipient_email
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid()

    msg.set_content(body_text)

    # Clean HTML version
    html_paragraphs = "".join(
        f"<p style='margin:0 0 12px 0;line-height:1.6;'>{html.escape(line)}</p>"
        for line in body_text.splitlines()
        if line.strip()
    )
    html_body = f"""
    <html>
      <body style="font-family: 'Segoe UI', Arial, sans-serif; color: #202124; background: #f8f9fa; padding: 24px;">
        <div style="max-width: 600px; margin: auto; background: #ffffff; border-radius: 12px; padding: 28px; border: 1px solid #e0e0e0;">
          <h2 style="color: #1a73e8; margin-top: 0;">🎉 Certificate of Participation</h2>
          {html_paragraphs}
        </div>
      </body>
    </html>
    """
    msg.add_alternative(html_body, subtype="html")

    for file_path in attachments:
        ctype, _ = mimetypes.guess_type(str(file_path))
        if ctype:
            maintype, subtype = ctype.split("/", 1)
        else:
            maintype, subtype = "application", "octet-stream"
        msg.add_attachment(
            file_path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=file_path.name,
        )

    return msg


def open_smtp_connection(email_cfg: dict) -> smtplib.SMTP_SSL:
    host = email_cfg.get("smtp_host", "smtp.gmail.com")
    port = int(email_cfg.get("smtp_port", 465))
    sender_email = clean_email(email_cfg.get("sender_email", ""))
    app_password = str(email_cfg.get("app_password", "")).replace(" ", "").strip()

    if not sender_email or not app_password or "YOUR_16_CHAR" in app_password:
        raise ValueError(
            "Gmail credentials not configured in Certificate/config.json!\n"
            "👉 Please set 'email.sender_email' and your 16-character Gmail 'email.app_password'.\n"
            "   (Create an App Password at: https://myaccount.google.com/apppasswords)"
        )

    context = ssl.create_default_context()
    server = smtplib.SMTP_SSL(host, port, context=context, timeout=30)
    server.login(sender_email, app_password)
    return server


# ============================================================
# WORKFLOWS
# ============================================================
def run_preview(config: dict, sample_name: str = "Aarav Sharma") -> None:
    print(f"🖼️ Generating preview certificate for: {sample_name}")
    # Force generating both PNG and PDF for preview so user can inspect immediately
    preview_cfg = json.loads(json.dumps(config))
    preview_cfg.setdefault("certificate", {})["attachment_format"] = "both"
    files = generate_certificate(sample_name, preview_cfg, filename_prefix="PREVIEW_Certificate")
    for f in files:
        print(f"   ✅ Created: {f}")


def run_generate_only(config: dict, csv_override: str | Path | None = None) -> None:
    people = load_participants(config, csv_override)
    total = len(people)
    start_from = int(config.get("data", {}).get("start_from_person", 1) or 1)

    print(f"\n🎨 Generating certificates for {total} participant(s) (no emails sent)...")
    for idx, person in enumerate(people, start=1):
        if idx < start_from:
            continue
        files = generate_certificate(person["Full Name"], config)
        names = ", ".join(f.name for f in files)
        print(f"   ✅ [{idx}/{total}] {person['Full Name']} -> {names}")
    print("\n🎉 All certificates generated inside output/ folder!\n")


def run_send_all(config: dict, csv_override: str | Path | None = None) -> None:
    data_cfg = config.get("data", {})
    email_cfg = config.get("email", {})

    people = load_participants(config, csv_override)
    total = len(people)
    start_from = int(data_cfg.get("start_from_person", 1) or 1)
    delay_sec = float(email_cfg.get("delay_between_emails_sec", 3) or 0)
    max_attempts = int(email_cfg.get("max_attempts", 3) or 3)

    log_path = resolve_path(data_cfg.get("sent_log_file", "sent_certificates.csv"))
    already_sent = load_sent_emails(log_path)

    print("\n" + "=" * 68)
    print("📧 CERTIFICATE GENERATION & EMAIL AUTOMATION")
    print(f"📂 Participants : {total}")
    print(f"📅 Fixed Date   : {config.get('certificate', {}).get('date', 'N/A')}")
    print(f"✍️  Signature    : {config.get('certificate', {}).get('signature_image') or config.get('certificate', {}).get('signature_text', 'N/A')}")
    print(f"📤 Sender Email : {email_cfg.get('sender_email')}")
    print(f"🔒 Already Sent : {len(already_sent)} / {total}")
    print("=" * 68)

    server = open_smtp_connection(email_cfg)
    print("🔐 Authenticated with SMTP server successfully!\n")

    sent_now = 0
    failed_count = 0

    try:
        for idx, person in enumerate(people, start=1):
            name = person["Full Name"]
            email = person["Email"]

            if idx < start_from:
                print(f"⏩ [{idx}/{total}] Skipping {name} (start_from_person={start_from})")
                continue

            if email in already_sent:
                print(f"⏭️  [{idx}/{total}] Already sent, skipping: {name} ({email})")
                continue

            if email.endswith("@example.com"):
                print(f"⏩ [{idx}/{total}] Skipping sample placeholder email: {name} ({email})")
                continue

            print(f"📨 [{idx}/{total}] Generating & sending certificate to: {name} ({email})...")
            attachments = generate_certificate(name, config)
            msg = build_email_message(name, email, attachments, email_cfg)

            success = False
            for attempt in range(1, max_attempts + 1):
                try:
                    server.send_message(
                        msg,
                        from_addr=clean_email(email_cfg.get("sender_email", "")),
                        to_addrs=[email],
                    )
                    success = True
                    break
                except (smtplib.SMTPServerDisconnected, smtplib.SMTPException, OSError) as ex:
                    print(f"   ⚠️ Attempt {attempt}/{max_attempts} failed: {ex}")
                    if attempt < max_attempts:
                        time.sleep(2)
                        try:
                            server.quit()
                        except Exception:
                            pass
                        server = open_smtp_connection(email_cfg)

            if success:
                record_sent(log_path, idx, name, email, attachments[0].name)
                already_sent.add(email)
                sent_now += 1
                print(f"   ✅ [{idx}/{total}] SENT: {name} ({email}) [{attachments[0].name}]")
                if delay_sec > 0 and idx < total:
                    time.sleep(delay_sec)
            else:
                failed_count += 1
                print(f"   ❌ [{idx}/{total}] FAILED after {max_attempts} attempts: {name} ({email})")
    finally:
        try:
            server.quit()
        except Exception:
            pass

    print("\n" + "=" * 68)
    print(f"🎉 DONE! Sent this run: {sent_now} | Failed: {failed_count} | Total sent: {len(already_sent)}/{total}")
    print("=" * 68 + "\n")


def interactive_menu(config: dict, csv_override: str | None) -> None:
    while True:
        print("\n" + "=" * 62)
        print("🎓 CERTIFICATE GENERATOR & EMAIL SENDER AUTOMATION")
        print("=" * 62)
        print("  1. Generate PREVIEW Certificate (check alignment first)")
        print("  2. Generate ALL Certificates only (save in output/)")
        print("  3. Generate & SEND ALL Certificates via Email (1-by-1)")
        print("  4. Reset sent log (sent_certificates.csv)")
        print("  0. Exit")
        print("=" * 62)

        choice = input("Enter choice (0-4): ").strip()
        try:
            if choice == "0":
                print("👋 Goodbye!")
                break
            elif choice == "1":
                sample = input("Enter sample name [Default: Aarav Sharma]: ").strip() or "Aarav Sharma"
                run_preview(config, sample)
            elif choice == "2":
                run_generate_only(config, csv_override)
            elif choice == "3":
                run_send_all(config, csv_override)
            elif choice == "4":
                log_path = resolve_path(config.get("data", {}).get("sent_log_file", "sent_certificates.csv"))
                if log_path.exists():
                    log_path.unlink()
                    print(f"🧹 Deleted {log_path.name}")
                else:
                    print("ℹ️ Sent log is already empty.")
            else:
                print("❌ Invalid choice.")
        except Exception as ex:
            print(f"\n❌ Error: {ex}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Certificate Generator & One-by-One Email Automation")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    parser.add_argument("--csv", default=None, help="Optional override CSV path")
    parser.add_argument("--preview", nargs="?", const="Aarav Sharma", help="Generate a preview certificate")
    parser.add_argument("--generate-only", action="store_true", help="Generate all certificates without emailing")
    parser.add_argument("--send", action="store_true", help="Generate and email certificates one-by-one")
    parser.add_argument("--reset-log", action="store_true", help="Clear sent_certificates.csv")
    args = parser.parse_args()

    config = load_config(args.config)

    if args.reset_log:
        log_path = resolve_path(config.get("data", {}).get("sent_log_file", "sent_certificates.csv"))
        if log_path.exists():
            log_path.unlink()
            print(f"🧹 Cleared {log_path.name}")
        if not (args.preview or args.generate_only or args.send):
            return

    if args.preview:
        run_preview(config, args.preview)
    elif args.generate_only:
        run_generate_only(config, args.csv)
    elif args.send:
        run_send_all(config, args.csv)
    else:
        interactive_menu(config, args.csv)


if __name__ == "__main__":
    main()
