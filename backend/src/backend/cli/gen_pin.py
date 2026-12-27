import sys
import termios
import tty

from argon2 import PasswordHasher


def _read_masked_pin(prompt: str = "Enter a 6 digit PIN: ") -> str:
    sys.stdout.write(prompt)
    sys.stdout.flush()
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    chars: list[str] = []
    try:
        tty.setraw(fd)
        while True:
            ch = sys.stdin.read(1)
            if ch in ("\r", "\n"):
                sys.stdout.write("\r\n")
                sys.stdout.flush()
                break
            if ch in ("\x7f", "\b"):
                if chars:
                    chars.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
            elif ch == "\x03":
                raise KeyboardInterrupt
            else:
                chars.append(ch)
                sys.stdout.write("*")
                sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    return "".join(chars)


_ph = PasswordHasher()


def generate_pin() -> str:
    while True:
        raw_input = _read_masked_pin()
        if len(raw_input) == 6 and raw_input.isdigit():
            break
        print("PIN must be exactly 6 digits.")

    return _ph.hash(raw_input)


if __name__ == "__main__":
    pin_hash = generate_pin()
    print(f"APP_PIN_HASH={pin_hash}")
