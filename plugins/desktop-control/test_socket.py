#!/usr/bin/env python3
"""Self-check for `server.py serve` on a Unix socket: `python3 test_socket.py`."""
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import time

SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")


def start(tmp, directory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(os.environ, HOME=tmp, DESKTOP_MCP_HOME=tmp, DESKTOP_MCP_SOCKET_DIR=directory,
               DESKTOP_MCP_PORT=str(port), DESKTOP_MCP_CHILDREN=os.path.join(tmp, "none"))
    return subprocess.Popen([sys.executable, SERVER, "serve"], env=env), port


def connect(path):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(10)
    s.connect(path)
    return s


def wait_for(path):
    for _ in range(100):
        try:
            return connect(path)
        except OSError:
            time.sleep(0.1)
    raise AssertionError("nothing listening on %s" % path)


def refused(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


with tempfile.TemporaryDirectory() as tmp:
    directory = os.path.join(tmp, "run")
    path = os.path.join(directory, "daemon.sock")
    os.mkdir(directory, 0o755)
    # A socket file nobody serves is replaced.
    with socket.socket(socket.AF_UNIX) as stale:
        stale.bind(path)
    daemon, port = start(tmp, directory)
    try:
        with wait_for(path) as s:
            s.sendall(b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n')
            assert json.loads(s.makefile().readline())["id"] == 1
        assert stat.S_IMODE(os.stat(directory).st_mode) == 0o700
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        assert refused(port), "a TCP port is open"
        # A second daemon neither steals the live socket nor falls back to TCP.
        second, port2 = start(tmp, directory)
        time.sleep(2)
        assert refused(port2)
        second.kill()
        second.wait()
        connect(path).close()
    finally:
        daemon.kill()
        daemon.wait()

    # A directory that is a symlink is not used.
    os.mkdir(os.path.join(tmp, "real"), 0o700)
    link = os.path.join(tmp, "link")
    os.symlink(os.path.join(tmp, "real"), link)
    daemon, port = start(tmp, link)
    try:
        time.sleep(2)
        assert not os.path.exists(os.path.join(tmp, "real", "daemon.sock"))
        assert refused(port)
    finally:
        daemon.kill()
        daemon.wait()

print("ok")
