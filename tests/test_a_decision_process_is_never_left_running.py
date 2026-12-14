# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A decision run in a child process (one whose patterns hold a class escape or a word
boundary) leaves no process behind: one interrupted while it waits
is stopped, one that crashes reads unknown saying so, and an exception it raises reaches the
caller."""
import os
import subprocess
import sys
import textwrap

import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

if not hasattr(os, "fork"):
    pytest.skip("decisions run in a child process only where the platform forks", allow_module_level=True)


def _run(body, tmp_path):
    out = tmp_path / "out.txt"
    program = textwrap.dedent("""
        import os, signal, subprocess, sys, threading, time
        from mathema_language import smt
        def o(p):
            return {"type": "object", "properties": {"x": p}, "required": ["x"]}
        def children():
            found = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True)
            return [int(p) for p in found.stdout.split() if p]
        def alive(pid):
            try:
                os.kill(pid, 0)
            except OSError:
                return False
            return True
        def say(text):
            with open(sys.argv[1], "w") as f:
                f.write(str(text))
    """) + textwrap.dedent(body)
    subprocess.run([sys.executable, "-c", program, str(out)], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=120)
    return out.read_text()


def test_an_interrupted_wait_stops_the_child(tmp_path):
    out = _run("""
        threading.Timer(2.0, lambda: os.kill(os.getpid(), signal.SIGINT)).start()
        left = []
        try:
            smt._schema_inclusion(o({"type": "string", "pattern": r"\\bx"}),
                                  o({"type": "string", "pattern": "x"}), backstop_seconds=60)
        except KeyboardInterrupt:
            left = children()
        time.sleep(0.5)
        running = [p for p in left if alive(p)]
        for p in running:
            os.kill(p, signal.SIGKILL)
        say(running)
    """, tmp_path)
    assert out == "[]", out


def test_a_crashed_child_reads_unknown_and_says_it_crashed(tmp_path):
    out = _run("""
        orig = smt.MembershipEncoding.__init__
        def boom(self, *a, **k):
            if smt._IN_CHILD:
                os.kill(os.getpid(), signal.SIGSEGV)
            return orig(self, *a, **k)
        smt.MembershipEncoding.__init__ = boom
        r = smt._schema_inclusion(o({"type": "string", "pattern": r"\\d"}),
                                  o({"type": "string", "pattern": "x"}))
        say(f"{r.verdict} {'crashed' in r.reason} {children()}")
    """, tmp_path)
    assert out == "unknown True []", out


def test_an_exception_in_the_child_reaches_the_caller(tmp_path):
    out = _run("""
        def raiser(self, *a, **k):
            raise KeyError("in the child")
        smt.MembershipEncoding.__init__ = raiser
        try:
            smt._schema_inclusion(o({"type": "string", "pattern": r"\\d"}),
                                  o({"type": "string", "pattern": "x"}))
            say("no exception")
        except KeyError:
            say(f"raised {children()}")
    """, tmp_path)
    assert out == "raised []", out
