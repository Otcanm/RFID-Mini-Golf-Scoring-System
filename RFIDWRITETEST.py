
import time
import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()
rfid = reader.READER

AUTH_BLOCK = 8
TEST_BLOCK = 10

test_data = list(b"RFID-TEST-123456")

print("\n==============================")
print("     RFID WRITE TEST")
print("==============================")
print("Place your card on the reader.")

try:
    # Detect card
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

    # Select card
    rfid.MFRC522_SelectTag(uid)

    # Authenticate
    auth_status = rfid.MFRC522_Auth(
        rfid.PICC_AUTHENT1A,
        AUTH_BLOCK,
        reader.KEY,
        uid
    )

    if auth_status != rfid.MI_OK:
        print("AUTHENTICATION FAILED!")
        raise RuntimeError("Could not authenticate card")

    print("Authentication successful!")

    # Back up original block 10
    original_data = rfid.MFRC522_Read(TEST_BLOCK)

    if original_data is None or len(original_data) != 16:
        raise RuntimeError("Could not back up block 10")

    original_data = list(original_data)

    print("Original block 10:", original_data)

    # Write test message
    print("\nWriting test message...")

    write_success = rfid.MFRC522_Write(
        TEST_BLOCK,
        test_data
    )

    print("Write function returned:", write_success)

    # Read back test message
    actual_data = rfid.MFRC522_Read(TEST_BLOCK)

    if actual_data == test_data:
        print("TEST WRITE VERIFIED!")
    else:
        print("TEST WRITE FAILED!")
        print("Expected:", test_data)
        print("Actual:  ", actual_data)

    # Restore original contents
    print("\nRestoring original block 10...")

    restore_success = rfid.MFRC522_Write(
        TEST_BLOCK,
        original_data
    )

    restored_data = rfid.MFRC522_Read(TEST_BLOCK)

    if restored_data == original_data:
        print("ORIGINAL DATA RESTORED!")
    else:
        print("WARNING: RESTORATION FAILED!")
        print("Original:", original_data)
        print("Current: ", restored_data)

finally:
    rfid.MFRC522_StopCrypto1()
    GPIO.cleanup()

print("\n==============================")
print("       TEST FINISHED")
print("==============================")
