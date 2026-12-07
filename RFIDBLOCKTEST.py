import time
import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()
rfid = reader.READER

BLOCK = 8

try:
    print("Place your card on the reader...")

    while True:
        status, tag_type = rfid.MFRC522_Request(
            rfid.PICC_REQIDL
        )

        if status == rfid.MI_OK:
            status, uid = rfid.MFRC522_Anticoll()

            if status == rfid.MI_OK:
                break

        time.sleep(0.1)

    card_id = reader.uid_to_num(uid)
    print("Card detected:", card_id)

    rfid.MFRC522_SelectTag(uid)

    auth = rfid.MFRC522_Auth(
        rfid.PICC_AUTHENT1A,
        BLOCK,
        reader.KEY,
        uid
    )

    print("Authentication status:", auth)

    if auth == rfid.MI_OK:
        print("\nReading block 8 ten times:\n")

        for attempt in range(1, 11):
            data = rfid.MFRC522_Read(BLOCK)

            if data is None:
                print(attempt, "FAILED")
            else:
                print("Attempt:", attempt)
                print("Bytes:", len(data))
                print("Data:", data)

            time.sleep(0.3)

    else:
        print("Authentication failed")

finally:
    rfid.MFRC522_StopCrypto1()
    GPIO.cleanup()
    