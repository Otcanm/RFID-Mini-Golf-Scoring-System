import time
import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()
rfid = reader.READER

AUTH_BLOCK = 8
TESTS = 10

print("\n================================")
print("   RFID AUTHENTICATION TEST")
print("================================")
print("Scan your card when prompted.")
print("This test will NOT write to it.\n")

successes = 0
failures = 0

try:
    for attempt in range(1, TESTS + 1):

        print("\nTest", attempt, "of", TESTS)
        print("Place card on reader...")

        card_id = None

        # Wait for a card
        while card_id is None:
            status, tag_type = rfid.MFRC522_Request(
                rfid.PICC_REQIDL
            )

            if status == rfid.MI_OK:
                status, uid = rfid.MFRC522_Anticoll()

                if status == rfid.MI_OK:
                    card_id = reader.uid_to_num(uid)

            time.sleep(0.1)

        print("Card detected:", card_id)

        # Select card
        rfid.MFRC522_SelectTag(uid)

        # Authenticate block 8
        auth_status = rfid.MFRC522_Auth(
            rfid.PICC_AUTHENT1A,
            AUTH_BLOCK,
            reader.KEY,
            uid
        )

        if auth_status != rfid.MI_OK:
            print("AUTHENTICATION FAILED")
            failures += 1
            rfid.MFRC522_StopCrypto1()
        else:
            print("Authentication successful!")

            # Read block 8
            data = rfid.MFRC522_Read(AUTH_BLOCK)

            if data is not None and len(data) == 16:
                print("Block 8 read successfully:", data)
                successes += 1
            else:
                print("BLOCK READ FAILED")
                failures += 1

            rfid.MFRC522_StopCrypto1()

        print("Remove card...")
        
        # Wait until card is removed
        while True:
            status, tag_type = rfid.MFRC522_Request(
                rfid.PICC_REQIDL
            )

            if status != rfid.MI_OK:
                break

            time.sleep(0.2)

        time.sleep(1)

finally:
    rfid.MFRC522_StopCrypto1()
    GPIO.cleanup()

print("\n================================")
print("          RESULTS")
print("================================")
print("Successful tests:", successes)
print("Failed tests:", failures)
print("Total tests:", TESTS)
print("================================")