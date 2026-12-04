import json
import os
import requests
from bs4 import BeautifulSoup

# Single CISIA CEnT-S Calendar URL used for checking and Telegram link
CISIA_URL = "https://testcisia.it/calendario.php?tolc=cents&l=gb&lingua=inglese"

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
STATE_FILE = "seen_seats.json"

# Filter options: keep both ["CENT@HOME", "CENT@UNI"], or remove one if you only want a specific format
ALLOWED_FORMATS = ["CENT@HOME", "CENT@UNI"]


def send_telegram(message: str):
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    response = requests.post(api_url, data=payload, timeout=15)
    response.raise_for_status()


def load_seen() -> set:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen(seen: set):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(seen)), f, indent=2)


def check_cisia():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    response = requests.get(CISIA_URL, headers=headers, timeout=20)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    table = soup.find("table")
    if not table:
        print("Could not locate the CISIA schedule table.")
        return

    seen_seats = load_seen()
    currently_available = set()

    for row in table.find_all("tr")[1:]:
        cols = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if len(cols) < 8:
            continue

        test_format, university, region, city, deadline, seats, state, test_date = cols[:8]

        if test_format.upper() not in ALLOWED_FORMATS:
            continue

        is_open = "AVAILABLE" in state.upper() and "NOT" not in state.upper()

        if is_open:
            seat_id = f"{test_format}|{university}|{city}|{test_date}"
            currently_available.add(seat_id)

            if seat_id not in seen_seats:
                seat_type = (
                    "🏠 HOME TEST (CENT@HOME)"
                    if "HOME" in test_format.upper()
                    else "🏛️ UNIVERSITY TEST (CENT@UNI)"
                )
                msg = (
                    f"🚨 <b>NEW CEnT-S SEAT AVAILABLE</b>\n\n"
                    f"<b>Exam Mode:</b> {seat_type}\n"
                    f"<b>University:</b> {university} ({city})\n"
                    f"<b>Test Date:</b> {test_date}\n"
                    f"<b>Available Seats:</b> {seats}\n"
                    f"<b>Registration Deadline:</b> {deadline}\n\n"
                    f"👉 <a href='{CISIA_URL}'>Open CISIA CEnT-S Calendar</a>"
                )
                send_telegram(msg)
                print(f"Notification sent: {seat_id}")

    save_seen(currently_available)


if __name__ == "__main__":
    check_cisia()

