#!/usr/bin/env python3
"""Log in on an Incus instance's serial console. Prints ok, or the stage that hung."""
import os, pty, select, subprocess, sys, time

host, user, password = sys.argv[1], sys.argv[2], sys.argv[3]
master, slave = pty.openpty()
proc = subprocess.Popen(["incus", "console", host], stdin=slave, stdout=slave, stderr=slave)
os.close(slave)
buf = b""


def expect(*patterns, timeout=8):
    global buf
    end = time.time() + timeout
    while time.time() < end:
        for i, p in enumerate(patterns):
            if p in buf:
                buf = buf[buf.index(p) + len(p):]
                return i
        r, _, _ = select.select([master], [], [], 0.2)
        if r:
            try:
                buf += os.read(master, 4096)
            except OSError:
                return None
    return None


def done(result):
    print(result)
    proc.kill()
    sys.exit(result != "ok")


os.write(master, b"\r")  # a getty already showing its prompt prints nothing until poked
r = expect(b"login: ", b"$ ")
if r == 1:
    # A login that hung earlier completed later and left a shell on the console: log it out.
    os.write(master, b"exit\r")
    r = expect(b"login: ", timeout=15)
if r is None:
    done("no-prompt")
os.write(master, user.encode() + b"\r")
if expect(b"Password: ") is None:
    done("no-password-prompt")
os.write(master, password.encode() + b"\r")
r = expect(b"$ ", b"incorrect")
if r is None:
    done("hang-after-password")
if r == 1:
    done("login-incorrect")
os.write(master, b"exit\r")
done("ok")
