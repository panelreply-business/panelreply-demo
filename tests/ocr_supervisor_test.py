"""Uncredited Linux process-tree controls. No OCR or namespace acceptance."""

import ctypes
import json
import os
from pathlib import Path
import runpy
import select
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "workspace" / "ocr-supervisor.py"
SUPERVISOR = runpy.run_path(str(HELPER))
PYTHON = "/usr/bin/python3"
MODELED_CHILD_LIST = "--modeled-child-list" in sys.argv
if MODELED_CHILD_LIST:
    sys.argv.remove("--modeled-child-list")


def fixture_children(registry):
    """Model only enumeration, with waitid proving each fixture PID is owned.

    The local host lacks /proc/.../children. This explicit harness mode uses
    PID registrations from its synthetic workers, never from product input.
    Actual fork/adoption/kill/wait/absence behavior still runs in the kernel.
    Ordinary CI does not enable this mode and reads the real kernel list.
    """
    result = []
    for item in Path(registry).read_bytes().split():
        pid = int(item)
        try:
            os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            continue
        result.append(pid)
    return result


def absent(pid):
    try:
        os.kill(pid, 0)
        return False
    except ProcessLookupError:
        return True


class SupervisorOwnershipTests(unittest.TestCase):
    def test_owned_child_list_is_fixed_bounded_and_closes_the_descriptor(self):
        function = SUPERVISOR["_owned_children"]
        for data, valid in [(b"31 32\n", True), (b"", True), (b"1 0 -2", False),
                            (b"2147483648", False), (b"PRIVATE", False),
                            (b"31 " * 1025, False), (b"9" * 16385, False), (b"31 3", False)]:
            calls = []
            parts = iter([data, b""])
            native = SimpleNamespace(getpid=lambda: 30, O_RDONLY=os.O_RDONLY, O_CLOEXEC=os.O_CLOEXEC,
                                     O_NOFOLLOW=os.O_NOFOLLOW,
                                     open=lambda *args: (calls.append(("open", args)), 7)[1],
                                     read=lambda *args: (calls.append(("read", args)), next(parts))[1],
                                     close=lambda fd: calls.append(("close", fd)))
            with mock.patch.dict(function.__globals__, {"os": native}):
                if valid:
                    self.assertEqual(function(), [int(item) for item in data.split()])
                else:
                    with self.assertRaises(RuntimeError):
                        function()
            expected = [("open", ("/proc/self/task/30/children", os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)), ("read", (7, 16385))]
            if data and len(data) <= 16384:
                expected.append(("read", (7, 16385-len(data))))
            self.assertEqual(calls, [*expected, ("close", 7)])

    def test_cleanup_never_signals_a_primary_pid_after_waitpid_reaps_it(self):
        function = SUPERVISOR["_finish_children"]
        calls = []
        results = iter([(31, 0), (0, 0), (32, signal.SIGKILL), ChildProcessError()])

        def waitpid(*args):
            result = next(results)
            if isinstance(result, Exception):
                raise result
            return result

        native = SimpleNamespace(waitpid=waitpid, waitstatus_to_exitcode=os.waitstatus_to_exitcode,
                                 WNOHANG=os.WNOHANG, kill=lambda pid, number: calls.append((pid, number)))
        clock = SimpleNamespace(monotonic=lambda: 0, sleep=lambda delay: None)
        with mock.patch.dict(function.__globals__, {"os": native, "time": clock, "_owned_children": lambda: [32]}):
            self.assertEqual(function(31, None), (True, 0))
        self.assertEqual(calls, [(32, signal.SIGKILL)])

    def test_cleanup_deadline_or_ownership_error_cannot_report_success(self):
        function = SUPERVISOR["_finish_children"]
        for unavailable in [False, True]:
            calls = []
            ticks = iter([0, 2])
            native = SimpleNamespace(waitpid=lambda *_: (0, 0), WNOHANG=os.WNOHANG,
                                     kill=lambda pid, number: calls.append((pid, number)))
            clock = SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda delay: self.fail("deadline already expired"))

            def owned():
                if unavailable:
                    raise FileNotFoundError()
                return [31]

            with mock.patch.dict(function.__globals__, {"os": native, "time": clock, "_owned_children": owned}):
                self.assertEqual(function(31, None), (False, None))
            self.assertEqual(calls, [(31, signal.SIGKILL)])

    def test_transient_empty_child_list_does_not_establish_process_absence(self):
        function = SUPERVISOR["_finish_children"]
        results = iter([(0, 0), (0, 0), (31, signal.SIGKILL), ChildProcessError()])
        lists = iter([[], [31]])
        calls = []

        def waitpid(*args):
            result = next(results)
            if isinstance(result, Exception):
                raise result
            return result

        native = SimpleNamespace(waitpid=waitpid, waitstatus_to_exitcode=os.waitstatus_to_exitcode,
                                 WNOHANG=os.WNOHANG, kill=lambda pid, number: calls.append((pid, number)))
        clock = SimpleNamespace(monotonic=lambda: 0, sleep=lambda delay: None)
        with mock.patch.dict(function.__globals__, {"os": native, "time": clock, "_owned_children": lambda: next(lists)}):
            self.assertEqual(function(31, None), (True, -signal.SIGKILL))
        self.assertEqual(calls, [(31, signal.SIGKILL)])


class SupervisorProcessTests(unittest.TestCase):
    def setUp(self):
        # This test process owns only disposable fixtures. Adopt failed test
        # descendants too, so a failing regression cannot leak its children.
        libc = ctypes.CDLL(None, use_errno=True)
        self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)
        self.children = []
        self.temporary = tempfile.TemporaryDirectory(prefix="ocr-supervisor-test-")
        self.registry = Path(self.temporary.name) / "synthetic-pids"
        self.registry.write_bytes(b"")

    def tearDown(self):
        for child in self.children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=3)
            for pipe in (child.stdin, child.stdout, child.stderr):
                if pipe is not None:
                    pipe.close()
        try:
            finish = SUPERVISOR["_finish_children"]
            if MODELED_CHILD_LIST:
                with mock.patch.dict(finish.__globals__, {"_owned_children": lambda: fixture_children(self.registry)}):
                    clean, _ = finish(None, None)
            else:
                clean, _ = finish(None, None)
            self.assertTrue(clean)
        finally:
            self.temporary.cleanup()

    def start(self, worker, *, supervised=True, expected_parent=None, fd_payload=None, ownership_unavailable=False, intermediate_parent=False, native_command=None):
        registration = f"""
import os
def register_fixture_pid():
    fd=os.open({str(self.registry)!r},os.O_WRONLY|os.O_APPEND)
    try: os.write(fd,(str(os.getpid())+'\\n').encode('ascii'))
    finally: os.close(fd)
os.register_at_fork(after_in_child=register_fixture_pid)
register_fixture_pid()
"""
        command = native_command or [PYTHON, "-I", "-S", "-B", "-c", registration + worker]
        pass_fds = ()
        if supervised:
            bootstrap = "import os,runpy; "
            preserved = ()
            if fd_payload is not None:
                reader, writer = os.pipe()
                os.write(writer, fd_payload)
                os.close(writer)
                pass_fds = (reader,)
                bootstrap += f"os.dup2({reader},3); os.set_inheritable(3,True); "
                if reader != 3:
                    bootstrap += f"os.close({reader}); "
                preserved = (3,)
            bootstrap += f"m=runpy.run_path({str(HELPER)!r}); "
            if ownership_unavailable:
                bootstrap += "m['_supervise'].__globals__['_owned_children']=lambda: (_ for _ in ()).throw(FileNotFoundError()); "
            elif MODELED_CHILD_LIST:
                bootstrap += f"h=runpy.run_path({str(Path(__file__).resolve())!r}); m['_supervise'].__globals__['_owned_children']=lambda: h['fixture_children']({str(self.registry)!r}); "
            parent = "os.getppid()" if intermediate_parent else str(os.getpid() if expected_parent is None else expected_parent)
            bootstrap += f"raise SystemExit(m['_supervise']({command!r}, {parent}, {preserved!r}))"
            command = [PYTHON, "-I", "-S", "-B", "-c", bootstrap]
        if intermediate_parent:
            controller = registration + f"""
import json,signal
pid=os.fork()
if pid==0: os.execv({PYTHON!r},{command!r})
os.write(1,(json.dumps({{'role':'supervisor','pid':pid}})+'\\n').encode())
while True: signal.pause()
"""
            command = [PYTHON, "-I", "-S", "-B", "-c", controller]
        try:
            child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, pass_fds=pass_fds)
        finally:
            for descriptor in pass_fds:
                os.close(descriptor)
        self.children.append(child)
        return child

    def identities(self, child, count):
        data = b""
        deadline = time.monotonic() + 3
        while data.count(b"\n") < count:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0)
            self.assertTrue(select.select([child.stdout], [], [], remaining)[0])
            chunk = os.read(child.stdout.fileno(), 2048)
            self.assertTrue(chunk)
            data += chunk
            self.assertLessEqual(len(data), 2048)
        records = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(len(records), count)
        return {record["role"]: record["pid"] for record in records}

    def test_normal_exit_preserves_binary_input_output_and_exit_code(self):
        child = self.start("import os,sys; data=sys.stdin.buffer.read(); os.write(1,data); os.write(2,b'bounded stderr'); raise SystemExit(7)")
        output, error = child.communicate(b"synthetic\x00bytes\xff", timeout=3)
        self.assertEqual((child.returncode, output, error), (7, b"synthetic\x00bytes\xff", b"bounded stderr"))
        self.assertTrue(absent(child.pid))

    def test_native_signal_dispositions_do_not_inherit_python_ignored_signals(self):
        for name, number in [("PIPE", signal.SIGPIPE), ("XFSZ", signal.SIGXFSZ)]:
            child = self.start("", native_command=["/bin/sh", "-c", f"kill -{name} $$; exit 9"])
            output, error = child.communicate(timeout=3)
            self.assertEqual((child.returncode, output, error), (128 + number, b"", b""))

    def test_cancel_reaps_owned_children_that_ignore_term_and_change_session(self):
        worker = """
import json,os,signal
signal.signal(signal.SIGTERM,signal.SIG_IGN)
role='wrapper'
if os.fork()==0:
    os.setsid()
    role='child'
    if os.fork()==0: role='grandchild'
os.write(1,(json.dumps({'role':role,'pid':os.getpid()})+'\\n').encode())
while True: signal.pause()
"""
        child = self.start(worker)
        pids = self.identities(child, 3)
        child.terminate()
        self.assertEqual(child.wait(timeout=3), 137)
        self.assertTrue(all(absent(pid) for pid in [child.pid, *pids.values()]))

    def test_natural_wrapper_exit_reaps_an_adopted_live_child(self):
        worker = """
import json,os,signal
reader,writer=os.pipe()
pid=os.fork()
if pid==0:
    os.close(reader)
    os.setsid()
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    os.write(1,(json.dumps({'role':'child','pid':os.getpid()})+'\\n').encode())
    os.write(writer,b'1')
    os.close(writer)
    while True: signal.pause()
os.close(writer)
assert os.read(reader,1)==b'1'
os.close(reader)
raise SystemExit(9)
"""
        child = self.start(worker)
        pids = self.identities(child, 1)
        self.assertEqual(child.wait(timeout=3), 9)
        self.assertTrue(absent(pids["child"]))

    def test_direct_monitor_kill_exposes_zombie_until_the_owner_waits(self):
        worker = """
import ctypes,json,os,signal
parent=os.getpid()
pid=os.fork()
if pid==0:
    assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0
    if os.getppid()!=parent: os._exit(1)
    os.write(1,(json.dumps({'role':'child','pid':os.getpid()})+'\\n').encode())
    while True: signal.pause()
while True: signal.pause()
"""
        child = self.start(worker, supervised=False)
        pid = self.identities(child, 1)["child"]
        child.kill()
        child.wait(timeout=3)
        # WNOWAIT proves termination without reaping it. Signal 0 still sees
        # this owned zombie, exactly the condition the native gate rejects.
        deadline = time.monotonic() + 3
        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG) is None:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.005)
        self.assertFalse(absent(pid))
        os.waitpid(pid, 0)
        self.assertTrue(absent(pid))

    def test_seccomp_descriptor_is_forwarded_without_supervisor_descriptors(self):
        worker = """
import os
assert os.read(3,100)==b'synthetic-policy'
assert os.read(3,1)==b''
for fd in range(4,64):
    try: os.fstat(fd)
    except OSError: continue
    raise AssertionError('Unexpected inherited descriptor')
os.write(1,b'forwarded')
"""
        child = self.start(worker, fd_payload=b"synthetic-policy")
        output, error = child.communicate(timeout=3)
        self.assertEqual((child.returncode, output, error), (0, b"forwarded", b""))

    def test_parent_identity_mismatch_starts_no_worker(self):
        child = self.start("raise AssertionError('must not run')", expected_parent=1)
        output, error = child.communicate(timeout=3)
        self.assertEqual((child.returncode, output, error), (125, b"", b""))

    def test_unavailable_owned_child_interface_starts_no_worker(self):
        child = self.start("raise AssertionError('must not run')", ownership_unavailable=True)
        output, error = child.communicate(timeout=3)
        self.assertEqual((child.returncode, output, error), (125, b"", b""))
        self.assertEqual(self.registry.read_bytes(), b"")

    def test_early_cancel_reaps_live_startup_child_without_parent_death_signal(self):
        worker = """
import json,os,signal
role='wrapper'
startup=os.eventfd(0,os.EFD_CLOEXEC)
if os.fork()==0:
    role='child'
os.write(1,(json.dumps({'role':role,'pid':os.getpid()})+'\\n').encode())
if role=='child': os.read(startup,8)
else:
    while True: signal.pause()
"""
        child = self.start(worker)
        pids = self.identities(child, 2)
        child.terminate()
        self.assertEqual(child.wait(timeout=3), 137)
        self.assertTrue(all(absent(pid) for pid in [child.pid, *pids.values()]))

    def test_command_line_rejects_an_unconfined_command(self):
        result = subprocess.run([PYTHON, "-I", "-S", "-B", str(HELPER), str(os.getpid()),
                                 PYTHON, "-c", "raise AssertionError('must not run')"],
                                capture_output=True, timeout=3, check=False)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (125, b"", b""))

    def test_completed_cli_rejection_keeps_status_under_shutdown_term(self):
        # CPython resets custom signals before collecting final cycles. Send
        # one real TERM in that phase without resetting handlers ourselves.
        # The actual CLI first rejects its own PID as the expected parent,
        # after signal setup but before it can fork a worker.
        reader, writer = os.pipe()
        os.close(writer)
        bootstrap = f"""
import gc,os,runpy,signal,sys
gc.disable()
class LateTerm:
    def __del__(self, kill=os.kill, pid=os.getpid, finalizing=sys.is_finalizing,
                number=signal.SIGTERM):
        if finalizing(): kill(pid(),number)
probe=LateTerm()
probe.cycle=probe
del probe
os.dup2({reader},3)
os.set_inheritable(3,True)
if {reader}!=3: os.close({reader})
sys.argv=[{str(HELPER)!r},str(os.getpid()),'/usr/bin/bwrap','--version']
runpy.run_path({str(HELPER)!r},run_name='__main__')
"""
        try:
            child = subprocess.Popen([PYTHON, "-I", "-S", "-B", "-c", bootstrap],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, pass_fds=(reader,))
        finally:
            os.close(reader)
        self.children.append(child)
        output, error = child.communicate(timeout=3)
        self.assertEqual((child.returncode, output, error), (125, b"", b""))
        self.assertTrue(absent(child.pid))
        self.assertEqual(self.registry.read_bytes(), b"")

    def test_parent_death_requests_cleanup_without_killing_the_reaper(self):
        worker = """
import json,os,signal
role='worker'
if os.fork()==0:
    role='descendant'
    os.setsid()
signal.signal(signal.SIGTERM,signal.SIG_IGN)
os.write(1,(json.dumps({'role':role,'pid':os.getpid()})+'\\n').encode())
while True: signal.pause()
"""
        child = self.start(worker, intermediate_parent=True)
        pids = self.identities(child, 3)
        child.kill()
        child.wait(timeout=3)
        deadline = time.monotonic() + 3
        while True:
            pid, status = os.waitpid(pids["supervisor"], os.WNOHANG)
            if pid:
                self.assertEqual(os.waitstatus_to_exitcode(status), 137)
                break
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.005)
        self.assertTrue(all(absent(pid) for pid in [child.pid, *pids.values()]))

    def test_isolated_interpreter_ignores_ambient_site_customization(self):
        sentinel = Path(self.temporary.name) / "ambient-startup-ran"
        (Path(self.temporary.name) / "sitecustomize.py").write_text(f"open({str(sentinel)!r},'w').write('unexpected')\n")
        with mock.patch.dict(os.environ, {"PYTHONPATH": self.temporary.name}):
            child = self.start("raise SystemExit(0)")
        output, error = child.communicate(timeout=3)
        self.assertEqual((child.returncode, output, error), (0, b"", b""))
        self.assertFalse(sentinel.exists())


if __name__ == "__main__":
    print("Ownership enumeration: " + ("MODELED; native cases 0" if MODELED_CHILD_LIST else "kernel /proc child list; native OCR cases 0"), flush=True)
    unittest.main(verbosity=2)
