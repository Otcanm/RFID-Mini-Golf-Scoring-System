
import time
import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522
from RPLCD.i2c import CharLCD

# ============================================================
# 9-HOLE GOLF SCORING CONFIGURATION
# ============================================================

HOLE_NUMBER = 1          # Change for each terminal: 1-9
TOTAL_HOLES = 9
MAX_STROKES = 15

CARD_TIMEOUT = 5
ENTRY_TIMEOUT = 20
DEBOUNCE_TIME = 0.03

# ============================================================
# LCD CONFIGURATION
# ============================================================

lcd = CharLCD(
    i2c_expander='PCF8574',
    address=0x27,
    port=1,
    cols=16,
    rows=2
)

# ============================================================
# KEYPAD CONFIGURATION (BCM GPIO)
# ============================================================

ROW_PINS = [5, 6, 13, 19]
COL_PINS = [12, 16, 20, 21]

KEYPAD = [
    ["1", "2", "3", "A"],
    ["4", "5", "6", "B"],
    ["7", "8", "9", "C"],
    ["*", "0", "#", "D"]
]

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

for pin in ROW_PINS:
    GPIO.setup(pin, GPIO.OUT)
    GPIO.output(pin, GPIO.LOW)

for pin in COL_PINS:
    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

# ============================================================
# RFID CONFIGURATION
# ============================================================

reader = SimpleMFRC522()
rfid = reader.READER

# We have successfully tested authentication on block 8.
RFID_AUTH_BLOCK = 8

# These are the three data blocks used by SimpleMFRC522.
RFID_BLOCKS = [8, 9, 10]

RFID_DATA_LENGTH = len(RFID_BLOCKS) * 16


# ============================================================
# LCD HELPER
# ============================================================

def lcd_show(line1, line2=""):
    lcd.clear()
    lcd.cursor_pos = (0, 0)
    lcd.write_string(str(line1)[:16])

    lcd.cursor_pos = (1, 0)
    lcd.write_string(str(line2)[:16])


# ============================================================
# KEYPAD HELPER
# ============================================================

def get_key():

    for r_idx, row_pin in enumerate(ROW_PINS):

        GPIO.output(row_pin, GPIO.HIGH)

        for c_idx, col_pin in enumerate(COL_PINS):

            if GPIO.input(col_pin) == GPIO.HIGH:

                time.sleep(DEBOUNCE_TIME)

                if GPIO.input(col_pin) == GPIO.HIGH:

                    while GPIO.input(col_pin) == GPIO.HIGH:
                        time.sleep(0.02)

                    GPIO.output(row_pin, GPIO.LOW)

                    return KEYPAD[r_idx][c_idx]

        GPIO.output(row_pin, GPIO.LOW)

    return None


# ============================================================
# RFID CARD SESSION
# ============================================================

def authenticate_card(expected_uid=None):
    """
    Detect, select and authenticate a card.

    Authentication uses block 8, which was successfully
    tested with the user's RFID card.

    Returns:
        (card_id, True) if authentication succeeds.
        (None, False) otherwise.
    """

    status, tag_type = rfid.MFRC522_Request(
        rfid.PICC_REQIDL
    )

    if status != rfid.MI_OK:
        return None, False

    status, uid = rfid.MFRC522_Anticoll()

    if status != rfid.MI_OK:
        return None, False

    card_id = reader.uid_to_num(uid)

    if expected_uid is not None and card_id != expected_uid:
        return card_id, False

    rfid.MFRC522_SelectTag(uid)

    auth_status = rfid.MFRC522_Auth(
        rfid.PICC_AUTHENT1A,
        RFID_AUTH_BLOCK,
        reader.KEY,
        uid
    )

    if auth_status != rfid.MI_OK:
        rfid.MFRC522_StopCrypto1()
        return card_id, False

    return card_id, True


# ============================================================
# RFID READ HELPER
# ============================================================

def read_card_data(expected_uid=None):
    """
    Authenticate once and read blocks 8, 9 and 10.

    Returns:
        (card_id, text) on success.
        (None, None) on failure.
    """

    card_id, authenticated = authenticate_card(expected_uid)

    if not authenticated:
        return None, None

    try:

        data = bytearray()

        for block_num in RFID_BLOCKS:

            block = rfid.MFRC522_Read(block_num)

            if not block or len(block) != 16:
                print("RFID read failed on block:", block_num)
                return None, None

            data.extend(block)

        text = data.decode("ascii", errors="replace")

        return card_id, text

    finally:
        rfid.MFRC522_StopCrypto1()


# ============================================================
# RFID CARD DETECTION
# ============================================================

def detect_card_id():
    """
    Detect a card without authenticating or reading data.
    """

    return reader.read_id_no_block()


# ============================================================
# CARD DATA HELPERS
# ============================================================

def normalize_card_text(raw_text):

    if raw_text is None:
        return ""

    return str(raw_text).strip(" \r\n\t")


def parse_scores(raw_text):
    """
    Read up to 9 comma-separated scores.

    Returns:
        List of scores if valid.
        None if card data is corrupted.
    """

    clean = normalize_card_text(raw_text)

    if clean == "":
        return []

    items = clean.split(",")

    if len(items) > TOTAL_HOLES:
        return None

    scores = []

    for item in items:

        item = item.strip()

        if not item.isdigit():
            return None

        score = int(item)

        if not 0 <= score <= MAX_STROKES:
            return None

        scores.append(score)

    return scores
    if "\x00" in clean:
    
        return None

# ============================================================
# RFID PAYLOAD PREPARATION
# ============================================================

def prepare_rfid_payload(payload):
    """
    Convert text into exactly 48 ASCII bytes.

    The three RFID data blocks each hold 16 bytes.
    """

    if not isinstance(payload, str):
        raise ValueError("RFID payload must be text")

    encoded = payload.encode("ascii")

    if len(encoded) > RFID_DATA_LENGTH:
        raise ValueError("RFID payload is too long")

    return encoded.ljust(RFID_DATA_LENGTH, b" ")


# ============================================================
# RFID WRITE AND VERIFY
# ============================================================


def write_card_payload(expected_uid, payload, already_authenticated=False):

    expected_data = prepare_rfid_payload(payload)

    if not already_authenticated:

        card_id, authenticated = authenticate_card(expected_uid)

        if not authenticated:
            print("RFID authentication failed during write.")
            return False

    try:

        for index, block_num in enumerate(RFID_BLOCKS):

            start = index * 16
            end = start + 16

            block_data = expected_data[start:end]

            write_success = rfid.MFRC522_Write(
                block_num,
                list(block_data)
            )

            if not write_success:
                print("Write failed on block:", block_num)
                return False

        actual_data = bytearray()

        for block_num in RFID_BLOCKS:

            block = rfid.MFRC522_Read(block_num)

            if not block or len(block) != 16:
                print("Verification read failed:", block_num)
                return False

            actual_data.extend(block)

        if bytes(actual_data) != expected_data:

            print("RFID verification mismatch!")
            print("Expected:", expected_data)
            print("Actual:  ", bytes(actual_data))

            return False

        print("RFID WRITE VERIFIED!")
        print("Card UID:", expected_uid)
        print("Saved:", payload)

        return True

    finally:
        rfid.MFRC522_StopCrypto1()


# ============================================================
# RFID CARD REMOVAL DETECTION
# ============================================================

def wait_for_card_removal(timeout=None):
    """
    Wait until no card is detected for 0.5 seconds.

    timeout=None means wait indefinitely.
    """

    start_time = time.time()
    removal_start = None

    lcd_show("Remove Card", "Please Wait...")

    while True:

        card_id = detect_card_id()

        if not card_id:

            if removal_start is None:
                removal_start = time.time()

            if time.time() - removal_start >= 0.5:
                return True

        else:
            removal_start = None

        if timeout is not None:
            if time.time() - start_time >= timeout:
                return False

        time.sleep(0.1)


# ============================================================
# SAVE TO EXPECTED CARD
# ============================================================

def write_to_expected_card(expected_uid, payload, timeout=CARD_TIMEOUT):
    """
    Wait for removal of the original card.
    Authenticate the same card once.
    Write and verify the score.
    """

    if not wait_for_card_removal(timeout):

        lcd_show(
            "Remove Card!",
            "Save Cancelled"
        )

        return False

    lcd_show(
        "Tap Same Card",
        "To Save Score..."
    )

    start_time = time.time()

    while time.time() - start_time < timeout:

        # Detect and authenticate in one operation.
        card_id, authenticated = authenticate_card()

        if card_id is not None:

            # Check that this is the original card.
            if card_id != expected_uid:

                rfid.MFRC522_StopCrypto1()

                lcd_show(
                    "Wrong Card!",
                    "Tap Original:"
                )

                time.sleep(1.2)

                lcd_show(
                    "Tap Same Card",
                    "To Save Score..."
                )

            elif not authenticated:

                print("Card found, but authentication failed.")

                lcd_show(
                    "Auth Failed!",
                    "Try Again"
                )

                time.sleep(1)

                lcd_show(
                    "Tap Same Card",
                    "To Save Score..."
                )

            else:

                lcd_show(
                    "Saving Score...",
                    "Please Wait"
                )

                try:

                    # Reuse the authenticated session.
                    success = write_card_payload(
                        expected_uid,
                        payload,
                        already_authenticated=True
                    )

                    if success:
                        return True

                    lcd_show(
                        "Verify Failed!",
                        "Not Saved"
                    )

                    return False

                except Exception as error:

                    print("RFID Write Error:", error)

                    rfid.MFRC522_StopCrypto1()

                    lcd_show(
                        "RFID Write Error",
                        "Check Card"
                    )

                    return False

        time.sleep(0.15)

    lcd_show(
        "Save Timed Out!",
        "Please Re-Tap"
    )

    return False



# ============================================================
# STROKE ENTRY
# ============================================================

def enter_strokes(timeout=ENTRY_TIMEOUT):

    entry = ""
    start_time = time.time()

    lcd_show(
        f"Hole {HOLE_NUMBER}/{TOTAL_HOLES}",
        "Strokes: (# OK)"
    )

    while time.time() - start_time < timeout:

        key = get_key()

        if key:

            start_time = time.time()

            # Reset card
            if key == "D":
                return "RESET"

            # Save score
            elif key == "#":

                if entry == "":
                    continue

                strokes = int(entry)

                if 1 <= strokes <= MAX_STROKES:
                    return strokes

                lcd_show(
                    "Invalid Score!",
                    f"Max: {MAX_STROKES}"
                )

                time.sleep(1.2)

                entry = ""

            # Clear entry
            elif key == "*":

                entry = ""

            # Number entry
            elif key.isdigit():

                if len(entry) < 2:
                    entry += key

            lcd_show(
                f"Hole {HOLE_NUMBER}/{TOTAL_HOLES}",
                f"> {entry}  # = OK"
            )

        time.sleep(0.05)

    return None


# ============================================================
# RESET-ONLY MODE FOR CORRUPTED CARDS
# ============================================================

def wait_for_reset_command(timeout=ENTRY_TIMEOUT):

    lcd_show(
        "Card Data Error",
        "D = Reset Card"
    )

    start_time = time.time()

    while time.time() - start_time < timeout:

        key = get_key()

        if key == "D":
            return True

        time.sleep(0.05)

    return False

# ============================================================
# MAIN PROGRAM
# ============================================================

try:

    if not 1 <= HOLE_NUMBER <= TOTAL_HOLES:
        raise ValueError("HOLE_NUMBER must be between 1 and 9")

    lcd_show(
        "Golf Scoring",
        f"Terminal {HOLE_NUMBER}/9"
    )

    time.sleep(2)

    while True:

        # ----------------------------------------------------
        # 1. DETECT, AUTHENTICATE AND READ RFID CARD
        # ----------------------------------------------------

        lcd_show(
            f"=== HOLE {HOLE_NUMBER}/9 ===",
            "Tap Card to Log"
        )

        card_id, raw_text = read_card_data()

        if not card_id:
            time.sleep(0.1)
            continue

        print("Card detected:", card_id)
        print("Card data:", repr(raw_text))

        scores = parse_scores(raw_text)

        # ----------------------------------------------------
        # 2. CHECK CARD DATA
        # ----------------------------------------------------

        if scores is None:

            lcd_show(
                "Card Data Error",
                "D = Reset Card"
            )

            if wait_for_reset_command():

                if write_to_expected_card(card_id, ""):

                    lcd_show(
                        "Card Cleared!",
                        "Ready for Player"
                    )

                else:

                    lcd_show(
                        "Reset Failed!",
                        "Try Again"
                    )

            else:

                lcd_show(
                    "Reset Timeout",
                    "Try Again"
                )

            time.sleep(2)
            wait_for_card_removal()
            continue

        current_total = sum(scores)

        lcd_show(
            f"Total: {current_total}",
            f"Holes: {len(scores)}/9"
        )

        time.sleep(1.5)

        # ----------------------------------------------------
        # 3. ENTER STROKES
        # ----------------------------------------------------

        result = enter_strokes()

        if result is None:

            lcd_show(
                "Timed Out!",
                "Score Not Saved"
            )

            time.sleep(2)
            wait_for_card_removal()
            continue

        # ----------------------------------------------------
        # 4. RESET CARD IF REQUESTED
        # ----------------------------------------------------

        if result == "RESET":

            if write_to_expected_card(card_id, ""):

                lcd_show(
                    "Card Cleared!",
                    "Ready for Player"
                )

            else:

                lcd_show(
                    "Reset Failed!",
                    "Please Retry"
                )

            time.sleep(2)
            wait_for_card_removal()
            continue

        # ----------------------------------------------------
        # 5. UPDATE THE CORRECT HOLE
        # ----------------------------------------------------

        while len(scores) < HOLE_NUMBER:
            scores.append(0)

        scores[HOLE_NUMBER - 1] = result

        # ----------------------------------------------------
        # 6. CALCULATE TOTAL AND PREPARE CARD DATA
        # ----------------------------------------------------

        new_total = sum(scores)

        payload = ",".join(
            str(score) for score in scores
        )

        print("Updated scores:", scores)
        print("New total:", new_total)
        print("RFID payload:", payload)

        # ----------------------------------------------------
        # 7. SAVE AND VERIFY CARD
        # ----------------------------------------------------

        if write_to_expected_card(card_id, payload):

            if HOLE_NUMBER == TOTAL_HOLES:

                lcd_show(
                    "ROUND COMPLETE!",
                    f"Final: {new_total}"
                )

                print("ROUND COMPLETE:", payload)
                time.sleep(4)

            else:

                lcd_show(
                    f"Hole {HOLE_NUMBER}: Saved",
                    f"Total: {new_total}"
                )

                time.sleep(2.5)

        else:

            lcd_show(
                "Save Failed!",
                "Please Retry"
            )

            time.sleep(2)

        # ----------------------------------------------------
        # 8. REQUIRE CARD REMOVAL BEFORE NEXT GOLFER
        # ----------------------------------------------------

        wait_for_card_removal()


except KeyboardInterrupt:

    print("Golf scoring system shutting down.")

    try:
        lcd_show(
            "System Offline",
            "Goodbye!"
        )

        time.sleep(1)

    except Exception:
        pass


except Exception as error:

    print("SYSTEM ERROR:", error)

    try:
        lcd_show(
            "System Error!",
            "Check Console"
        )

        time.sleep(3)

    except Exception:
        pass


finally:

    try:
        lcd.clear()
        lcd.close()
    except Exception:
        pass

    GPIO.cleanup()

    print("GPIO cleaned up.")