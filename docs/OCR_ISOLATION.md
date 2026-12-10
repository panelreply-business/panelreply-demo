# Restricted OCR worker

Date: 2026-11-20.

## Status

The required worker policy and native verifier are implemented. Policy/adapter unit tests pass. Actual OS isolation is BLOCKED in the current development environment. Its first unprivileged bubblewrap attempt failed when creating a network namespace with `NETLINK_ROUTE: Operation not permitted`. That attempt was not repeated. No privileged command, namespace setting, host security policy or deployment configuration was changed.

The six native deny tests are NOT TESTED locally. The script is prepared for an authorized Linux CI runner that permits unprivileged user namespaces. A passing result on CI would apply to that runner. The intended hosting environment still needs its own verified boundary before customer uploads.

CI run 67 also returned BLOCKED with zero native deny cases. Its `isolation_unavailable` reason and null engine version establish that the first wrapped engine-version probe failed. They do not establish a host namespace denial. The packages installed successfully, but the adapter discarded the failure stderr. A worker configuration, mount, loader or seccomp problem remains possible. [Run 67 evidence](evidence/ocr-isolation-run67.json) preserves that indeterminate result.

The CI verifier observes the same readiness attempt and retains at most 4 KiB of stderr per fixed stage, with at most four records, plus exit code/signal and safe launch error codes. The observer adds no command or retry. Explicit namespace-denial messages may confirm a host blocker. Known dependency, launcher/configuration errors and `SIGSYS` return FAIL. Other unavailable states remain BLOCKED with the cause marked unconfirmed. No generic `isolation_unavailable` result alone establishes an external blocker.

The existing private local application continues to use resource limits by default. A process limit is not OS isolation. No public service or integration was enabled.

Run 91 reached the fixed Python normalizer on Ubuntu 26.04 after passing both Tesseract readiness stages. Python then exited 2 with `EPERM` while opening its script, so no native denial case ran. A [separate compatibility correction](OCR_FIOCLEX_COMPATIBILITY_2026_11_23.md) keeps every ioctl denied and changes only the error returned for the exact native x86_64 `FIOCLEX` request. Tagged CPython source explains why `EACCES` permits its existing `fcntl` fallback. Portable decision tests pass. Native startup and all six isolation cases remain pending exact-source CI. The Ubuntu 24.04 namespace result remains separate.

## Explicit mode

The internal factory accepts:

```js
const service = createOcrService({
  isolation: 'required',
  privateDataDir: require('node:path').dirname(store.filename),
});
```

These options are not accepted from HTTP input. `store` must be the already-opened private store. The application entrypoints supply its actual directory to the factory while retaining the existing resource-limits mode. Required mode first checks the trusted filesystem context described below. Before any namespace or mount invocation, it then reads only `/usr/bin/bwrap --version` through the existing process limits, with no image input, a 1 KiB combined stdout/stderr limit and the existing readiness deadline. It requires a stable numeric upstream version of at least 0.12.0. Older, prerelease, vendor-suffixed and malformed banners fail closed with `isolation_dependency_unsupported`. Missing, failed, oversized or timed-out reads fail with `isolation_dependency_unavailable`. The dependency check repeats when the readiness cache expires. It does not prove the installed binary's authenticity or successful OS isolation.

The gate addresses [CVE-2026-87766](https://ubuntu.com/security/CVE-2026-87766), a sandbox-setup symlink flaw fixed upstream in 0.12.0. Ubuntu's [USN-8779-2](https://ubuntu.com/security/notices/USN-8779-2) states that its 0.9.0-1ubuntu0.3 update reverted the fix. Existing run 67/68 evidence remains historical evidence for that older dependency. No package or host policy was changed by this gate.

After the version gate passes, required mode wraps engine readiness, pixel normalization, initial OCR and orientation fallback. It never retries without isolation. Unsupported architecture, denied namespaces, failed seccomp setup or a failed engine probe make OCR unavailable. Manual entry remains available. A successful readiness response only means the configured worker can launch its fixed dependencies. It does not replace the native deny tests.

The existing `resource-limits` mode remains explicit in the factory implementation. Changing application hosting or deployment configuration is outside this change.

## Policy

- Linux x86_64 only. The factory rejects a root caller and unsupported platforms for required isolation.
- Fixed `/usr/bin/bwrap`, launched through the existing `/usr/bin/prlimit` limits. No shell, executable selection, path selection or environment inheritance from an HTTP request.
- Separate required user, PID, network, IPC, UTS and cgroup namespaces. No `try` namespace options and no shared-network fallback.
- UID/GID 65534 inside the worker, dropped capabilities, a new session and `--die-with-parent`.
- A read-only `/usr` runtime, fixed library symlinks, namespace-local `/proc`, minimal `/dev` and an empty read-only root. The protected repository, private data and home directory paths must not overlap the runtime mount. The fixed normalizer script is the one intended repository-file exception. Host temporary files receive no separate mount.
- The normalizer gets only its fixed script mounted at `/app/ocr-preprocess.py`. Python runs with `-I -B` and fixed arguments. Input and output use pipes.
- A fixed x86_64 seccomp filter blocks socket operations, process creation, identity changes, cross-process access, namespace/mount changes, kernel modules, keyrings, io_uring and other listed privileged interfaces. Other architectures and the x32 ABI are killed rather than interpreted using the wrong syscall numbers.
- Every ioctl remains denied. Only syscall 16 with the full 64-bit request equal to Linux `FIOCLEX` (`0x5451`) returns `EACCES`. Other requests, including `FIONCLEX` and requests with a nonzero high word, retain `EPERM`. The denial lets CPython try the already-permitted `fcntl` descriptor-flag operations. It does not execute an ioctl or grant a new syscall permission.
- All existing address-space, CPU, file, descriptor, image, output, wall-time, concurrency, cancellation and shutdown limits remain.

The filter is a targeted deny policy combined with namespaces and read-only mounts. It is not a syscall allowlist, a dependency vulnerability scan or proof against every native-library exploit. Keep Tesseract, Leptonica, Python, Pillow, bubblewrap and the host kernel maintained. Do not assume the policy works on a host where it has not been tested.

## Trusted filesystem context

Required mode resolves the runtime mount, the opened store directory, the loaded repository, the environment-derived home and the OS account home. Each directory must already exist. Input must be an absolute, nonempty, well-formed string without NUL bytes. Native `realpath` resolves the original spelling before any lexical collapse of `..`, then a directory check verifies the result. Missing leaves, broken links, link loops, permission errors and nondirectory components fail closed. The factory never substitutes a guessed nearest existing parent.

Neither a protected directory inside `/usr` nor a protected ancestor containing `/usr` is supported. An installation under `/usr`, or a home configured there, therefore cannot use required mode. Component boundaries distinguish `/usr` from a separate `/usr-adjacent` directory. Existing private-storage ownership, permission and link restrictions still apply independently.

The normalizer and supervisor must be regular files at exactly `workspace/ocr-preprocess.py` and `workspace/ocr-supervisor.py` beneath the canonical loaded repository. A redirected script is refused. Only the normalizer is mounted inside the sandbox. Repository and home roots come from the running module and local account APIs, not caller-supplied replacement roots. The server derives the data directory from `store.filename`, not an HTTP field.

The check runs before even the dependency-version child, before every later child, before cached readiness reuse, and before a successful readiness result. Failures return only the fixed reasons `isolation_path_overlap` or `isolation_path_context_unavailable`. The native verifier classifies these as configuration FAIL with no native denial cases claimed. Existing namespace-denial classification remains unchanged. Resource-limits mode performs none of this path inspection.

This is a configuration preflight for a trusted, stable host filesystem. [Node's filesystem documentation](https://nodejs.org/docs/latest-v24.x/api/fs.html#fsrealpathpath-options-callback) states that canonical names are not unique through bind mounts or hard links. These checks do not establish the absence of such aliases, pin mount-source handles, prevent concurrent privileged path replacement, or establish the contents or authenticity of `/usr`. Operators must keep private content and aliases out of the runtime tree. Native denial tests on the intended host remain required.

[The focused repair record](OCR_PATH_BOUNDARY_2026_11_23.md) distinguishes reproduced factory failures from unexecuted native behavior.

## Owned worker cleanup — November 28, 2026

[Run 107's Ubuntu 26 timeout case](https://github.com/panelreply-business/panelreply-demo/actions/runs/46167231758/job/141047364269) terminated Bubblewrap but found its namespace child still present as a zombie under PID 1. The original signal-zero absence assertion remains required. A terminated child still exists until its parent waits for it. [Linux wait semantics](https://man7.org/linux/man-pages/man2/waitpid.2.html).

Required-mode engine and normalizer invocations now run beneath one disposable supervisor, using fixed `/usr/bin/python3 -I -S -B workspace/ocr-supervisor.py` under the existing `prlimit` bounds. Python is an explicit runtime prerequisite. [Isolated mode and disabled site startup](https://docs.python.org/3/using/cmdline.html) prevent ambient Python path, user-site and site customization from running before supervision. Node still supplies only the fixed environment. No runtime package installation occurs.

The supervisor sets `PR_SET_CHILD_SUBREAPER` only on itself. It receives cancellation through `SIGTERM`, sends `SIGKILL` only to its own unreaped children, and waits for all adopted descendants before it exits. The kernel-owned `/proc/self/task/<supervisor-pid>/children` interface must be readable before any worker starts. Missing or malformed ownership information fails closed. A single thread performs every wait and ownership update, so a PID read from that child list cannot be reused before this supervisor reaps it. [Linux subreaper semantics](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html). The [child-list interface can omit children during concurrent exits](https://man7.org/linux/man-pages/man5/proc_tid_children.5.html). Cleanup repeats bounded observations and accepts absence only when `waitpid` reports no children, never from an empty list.

The pinned [Bubblewrap source](https://github.com/containers/bubblewrap/blob/2a76602a8c71f36c1527cf9fc3417d9149822e0c/bubblewrap.c) creates its namespace child before releasing a startup eventfd and before the child's later parent-death binding. Cleanup must therefore handle adopted live children as well as zombies. It does not rely only on the parent-death chain. The supervisor preserves every existing namespace, mount, identity, seccomp, resource and worker argument. It forwards only stdin, stdout, stderr and the existing seccomp descriptor. The native verifier additionally uses bounded identity pipes, closed before the worker executes.

The recognition deadline remains unchanged. Cleanup has a separate one-second bound and cannot return success until `waitpid` reports no children. A cleanup failure or interrupted supervisor closes the OCR service. Node closes its parent-side stdio after that failed exit so a remaining descendant cannot hold shutdown open through an inherited pipe. This remains a failure and does not establish descendant absence. Readiness reports `isolation_supervisor_unavailable` as FAIL with zero native acceptance credit. Normal worker output and exit status remain intact. The dependency-version read and resource-limits mode retain their existing direct process behavior.

`tests/ocr_supervisor_test.py` supplies uncredited process and ownership controls. Ordinary Linux CI runs its real kernel child-list path. The explicit local `--modeled-child-list` harness option models only ownership enumeration on hosts lacking that interface, while exercising real fork, adoption, termination, waiting and signal-zero absence. It is not a product option, fallback or native isolation pass. The six native methods retain their original assertions and additionally check distinct supervisor, Bubblewrap monitor and namespace-child identities. Exact-source native CI remains required.

## Native verification

Install test dependencies only on an authorized disposable runner. Do not use `sudo` to run the verifier, a setuid/setgid bubblewrap binary, privileged containers or changes to kernel namespace policy to force a passing result.

```bash
node scripts/test-ocr-isolation.cjs /tmp/panelreply-ocr-isolation.json
```

The verifier uses only checked-in synthetic labels and a newly created synthetic host-only canary. It makes no connection to any address. It checks six cases:

1. The host-only canary is unreadable and writes to the runtime/root mounts fail with `EROFS`.
2. The network namespace differs from the parent. Creating IPv4, IPv6 or Unix sockets fails with `EPERM`.
3. The worker has UID/GID 65534, zero effective capabilities, no-new-privileges, active seccomp, denied identity changes/forks and the exact process limits.
4. The actual normalizer and Tesseract process a synthetic label inside the required worker.
5. Cancellation leaves neither the wrapper nor its recorded namespace child alive when the operation returns.
6. Timeout leaves neither process alive when the operation returns.

The synthetic private directory is created before readiness and supplied to every required-mode service. It and any canary are deleted on early readiness failure and after the tests. Rejected dependency versions and known dependency/configuration errors return `FAIL`, exit 1, with zero deny cases claimed. Namespace restrictions and indeterminate startup failures return `BLOCKED`, exit 2. Failed assertions return `FAIL`, exit 1. All six cases must pass to return `PASS`, exit 0. CI must preserve the result JSON and distinguish BLOCKED from PASS.

## Primary implementation references

- [Bubblewrap policy and namespace options](https://github.com/containers/bubblewrap/blob/main/bwrap.xml)
- [Bubblewrap project security scope](https://github.com/containers/bubblewrap)
- [Linux seccomp filter behavior and limitations](https://docs.kernel.org/userspace-api/seccomp_filter.html)

These describe the mechanisms. The native verifier supplies the environment-specific evidence. Neither source alone establishes that this PanelReply configuration has run successfully.
