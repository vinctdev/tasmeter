"""Print an Argon2 hash of the MQTT password, for TASMETER_MQTT_PASSWORD_HASH."""

import sys
from getpass import getpass

from pwdlib.hashers.argon2 import Argon2Hasher


def main() -> None:
    if sys.stdin.isatty():
        password = getpass("MQTT password: ")
        if getpass("Repeat password: ") != password:
            sys.exit("Passwords do not match.")
    else:
        password = sys.stdin.readline().rstrip("\n")
    if not password:
        sys.exit("Password must not be empty.")
    print(Argon2Hasher().hash(password))


if __name__ == "__main__":
    main()
