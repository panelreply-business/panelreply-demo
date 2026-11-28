"""Own and reap one required-mode Bubblewrap process tree.

Runs under the existing prlimit bounds, outside the unchanged sandbox. TERM
requests cancellation. The supervisor stays alive while killing and waiting
for its own children, including children adopted after Bubblewrap exits.
It neither changes Node's process attributes nor searches unrelated PIDs.
"""

import ctypes
import json
import os
import select
import signal
import stat
import sys
import time


FAILED = 125
REAP_SECONDS = 1.0
CHILD_LIST_BYTES = 16384
MAX_CHILDREN = 1024
PR_SET_PDEATHSIG = 1
PR_SET_CHILD_SUBREAPER = 36


def _owned_children():
    # Only this single-threaded process reaps its children. Until waitpid
    # reaps one, its PID cannot be reused by an unrelated process.
    filename = f"/proc/self/task/{os.getpid()}/children"
    descriptor = os.open(filename, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        data = b""
        for _ in range(4):
            chunk = os.read(descriptor, CHILD_LIST_BYTES + 1 - len(data))
            data += chunk
            if len(data) > CHILD_LIST_BYTES:
                raise RuntimeError()
            if not chunk:
                break
        else:
            raise RuntimeError()
    finally:
        os.close(descriptor)
    fields = data.split()
    if data and not data[-1:].isspace():
        raise RuntimeError()
    if len(fields) > MAX_CHILDREN or any(not item.isdigit() for item in fields):
        raise RuntimeError()
    children = [int(item) for item in fields]
    if any(pid <= 1 or pid > 0x7fffffff or pid == os.getpid() for pid in children):
        raise RuntimeError()
    return children


def _finish_children(primary, primary_status):
    deadline = time.monotonic() + REAP_SECONDS
    failed = False
    while True:
        try:
            for _ in range(MAX_CHILDREN):
                pid, status = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    break
                if pid == primary:
                    primary_status = os.waitstatus_to_exitcode(status)
                    primary = None
        except ChildProcessError:
            return not failed, primary_status
        except OSError:
            return False, primary_status
        try:
            for pid in _owned_children():
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        except Exception:
            failed = True
            if primary is not None:
                try:
                    os.kill(primary, signal.SIGKILL)
                except OSError:
                    pass
        if time.monotonic() >= deadline:
            return False, primary_status
        time.sleep(0.005)


def _supervise(command, expected_parent, preserved_fds=(), diagnostic_fd=None):
    """Internal injection point permits synthetic process-tree tests only."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.restype = ctypes.c_int
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    requested = False
    primary = None
    primary_status = None
    reader = writer = None

    def stop(_number, _frame):
        nonlocal requested
        requested = True

    try:
        for descriptor in preserved_fds:
            os.fstat(descriptor)
        if diagnostic_fd is not None:
            mode = os.fstat(diagnostic_fd).st_mode
            if not (stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode)):
                raise RuntimeError()
        reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
        signal.set_wakeup_fd(writer, warn_on_full_buffer=False)
        signal.signal(signal.SIGCHLD, lambda _number, _frame: None)
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, stop)
        # Both attributes apply only to this disposable supervisor. A parent
        # death asks it to reap, rather than killing the reaper itself.
        for option, value in ((PR_SET_CHILD_SUBREAPER, 1), (PR_SET_PDEATHSIG, signal.SIGTERM)):
            if libc.prctl(option, value, 0, 0, 0) != 0:
                raise OSError(ctypes.get_errno(), "Supervisor setup failed")
        if os.getppid() != expected_parent:
            return FAILED
        # Some container kernels omit this interface. Refuse to fork before
        # discovering that live adopted children could not be enumerated.
        if _owned_children():
            return FAILED
        if requested:
            return 128 + signal.SIGKILL
        primary = os.fork()
        if primary == 0:
            try:
                signal.set_wakeup_fd(-1)
                for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGCHLD):
                    signal.signal(number, signal.SIG_DFL)
                # Match subprocess's restore_signals behavior. Python itself
                # ignores these, but the native launcher must not inherit that.
                for name in ("SIGPIPE", "SIGXFZ", "SIGXFSZ"):
                    if hasattr(signal, name):
                        signal.signal(getattr(signal, name), signal.SIG_DFL)
                # prlimit fixes RLIMIT_NOFILE at 64. Only the existing
                # seccomp pipe and explicit test-info pipe survive exec.
                for descriptor in range(3, 64):
                    if descriptor not in preserved_fds:
                        try:
                            os.close(descriptor)
                        except OSError:
                            pass
                os.execv(command[0], command)
            except BaseException:
                os._exit(FAILED)
        if diagnostic_fd is not None:
            os.write(diagnostic_fd, (json.dumps({"wrapperPid": primary}) + "\n").encode("ascii"))
            os.close(diagnostic_fd)
            diagnostic_fd = None
        for descriptor in preserved_fds:
            os.close(descriptor)
        os.close(0)
        while not requested and primary is not None:
            # Signals only set a flag/write the wakeup pipe. They never reap
            # or kill between this waitpid result and the ownership update.
            for _ in range(MAX_CHILDREN):
                try:
                    pid, status = os.waitpid(-1, os.WNOHANG)
                except ChildProcessError:
                    break
                if pid == 0:
                    break
                if pid == primary:
                    primary_status = os.waitstatus_to_exitcode(status)
                    primary = None
            else:
                raise RuntimeError()
            if requested or primary is None:
                break
            readable, _, _ = select.select([reader], [], [], None)
            if readable:
                try:
                    os.read(reader, 4096)
                except BlockingIOError:
                    pass
        clean, primary_status = _finish_children(primary, primary_status)
        if not clean or primary_status is None:
            return FAILED
        return primary_status if primary_status >= 0 else 128 - primary_status
    except Exception:
        # Setup failures before fork cannot leave a worker. A later error
        # must remain a cleanup failure, never a normal OCR completion.
        if primary is not None and primary > 0:
            _finish_children(primary, primary_status)
        return FAILED
    finally:
        signal.set_wakeup_fd(-1)
        for descriptor in (reader, writer, diagnostic_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


def main():
    arguments = sys.argv[1:]
    diagnostic_fd = None
    if arguments[:1] == ["--diagnostic-fd=5"]:
        diagnostic_fd = 5
        arguments = arguments[1:]
    if len(arguments) < 3 or not arguments[0].isdigit() or not 1 < int(arguments[0]) <= 0x7fffffff \
            or arguments[1] != "/usr/bin/bwrap":
        return FAILED
    command = arguments[1:]
    preserved = (3, 4) if command[1:3] == ["--info-fd", "4"] else (3,)
    return _supervise(command, int(arguments[0]), preserved, diagnostic_fd)


if __name__ == "__main__":
    # Finish the bounded cleanup path before exiting. Python teardown resets
    # signal handlers, allowing a late TERM to replace that status.
    # Worker output and diagnostics use raw descriptors, not Python buffers.
    os._exit(main())
