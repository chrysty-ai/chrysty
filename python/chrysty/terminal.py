"""The terminal of its program, for whoever sits there: it asks for the code from the Studio, the first time; and Enter is
its button."""
import os
import sys


def somebody():
    """Whether the question can be read here, and answered. (In the background, reading would put the program to sleep.)"""
    try:
        if not (sys.stdout.isatty() and os.isatty(0)):
            return False
        if os.name != "nt":
            return os.tcgetpgrp(0) == os.getpgrp()
        import ctypes
        import msvcrt

        mode = ctypes.c_ulong()  # nothing at all ("NUL") says that it is a terminal, too: only a real one has a mode
        return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(msvcrt.get_osfhandle(0)), ctypes.byref(mode)))
    except (OSError, ValueError, AttributeError):
        return False


def ask(question, wait):
    """What they type: "" when they only press Enter, None when nobody can be asked. `wait` waits for a moment, and says
    whether to go on: nothing here ever holds the program, or keeps what is typed for it later."""
    if not somebody():
        return None
    _show(f"{question} ")
    words = ""
    while wait():
        if os.name == "nt":
            import msvcrt

            while msvcrt.kbhit():
                key = msvcrt.getwch()
                if key in "\r\n":
                    _show("\n")
                    return words.strip()
                if key in "\0\xe0":
                    msvcrt.getwch()  # an arrow: two keys
                elif key == "\b" and words:
                    words = words[:-1]
                    _show("\b \b")
                elif " " <= key <= "~":
                    words += key
                    _show(key)
        else:
            import select

            if select.select([0], [], [], 0)[0]:
                line = os.read(0, 200)
                return line.decode("ascii", "ignore").strip() if line else None  # Ctrl+D: they won't
    return None


def presses(run, wait):
    """Calls run() each time somebody presses Enter here, while `wait` says so. False: there is nobody."""
    if not somebody():
        return False
    while wait():
        if os.name == "nt":
            import msvcrt

            while msvcrt.kbhit():
                if msvcrt.getwch() in "\r\n":
                    run()
        else:
            import select

            if select.select([0], [], [], 0)[0]:
                line = os.read(0, 200)
                if not line:
                    return True  # Ctrl+D: nothing more comes from here
                if b"\n" in line:
                    run()
    return True


def _show(text):
    sys.stdout.write(text)
    sys.stdout.flush()
