# Read-only Safari PTY inventory diagnostic

Run 111's one installation attempt reached its 600-second bound with zero captured stdout and stderr. Its installation outcome remains UNKNOWN. This next diagnostic tests an output transport on a read-only inventory command. It cannot establish the installer's output behavior or recover the cause of the earlier timeout.

## Evidence order and scope

The existing six native Safari methods, three-mode file probe, strict-file comparison and piped update inventory run first. Their sessions close and their product reports and screenshots upload before this diagnostic can start. Both uploads must provide successful outcomes, artifact IDs and SHA-256 digests. The old update-experiment step must be skipped.

The helper verifies all six finalized method records, clean and stable source, prior diagnostic cleanup, and matching original, probe and piped-inventory installation identities. It requires an ordinary user on the existing hosted Intel macOS 15 job. It reads runtime identity before and after its observations, including after a command timeout. It rechecks source and the exact baseline report hashes afterward.

One command observes process names after those native sessions have closed.

```text
/bin/ps -A -c -o comm=
```

The report contains only counts for exact reported names Safari, safaridriver, softwareupdate and softwareupdated. All other names remain unrecorded. These are reported-name matches. They do not attest executable identity, establish same-process persistence or prove an installation blocker. Zero matches do not prove the associated application or service is absent.

One separate command observes update inventory with PTY stdout.

```text
/usr/sbin/softwareupdate --list
```

The helper calls `os.openpty()` and supplies the slave descriptor only as stdout. Stdin stays DEVNULL, stderr stays a separate pipe, shell execution is disabled, and the child starts a new session. The parent closes its slave descriptor immediately. It never writes to the master, configures a controlling terminal, opens an interactive shell or forwards input.

The command selects, downloads and installs no update. The helper quits no application and changes no OS, security, TCC or preference setting. The existing installer arguments and admission remain unchanged.

## Bounds and incomplete observations

Run 112 exceeded the original 512-line process parser limit. The 2,048-line limit provides fourfold parser headroom while retaining the same 64 KiB capture cap and 2-second command deadline.

| Operation | Bound |
| --- | --- |
| Process command | 2 seconds |
| Process output | 64 KiB combined, 2,048 physical lines, 2,048 bytes per line |
| PTY inventory command | 30 seconds |
| PTY inventory output | 64 KiB combined |
| Owned-process cleanup | TERM, up to 1 second, then KILL and up to 1 second to reap |
| Workflow diagnostic step | 4 minutes, including existing bounded source/runtime reads and artifact preparation |

The reader may read one extra byte to detect overflow. It retains at most 64 KiB and reports the limit violation. It records stream byte counts, first-byte timing, EOF mechanism, command outcome and cleanup state. Raw output, process arguments and process paths never enter the diagnostic artifact.

The process observation records `capturedPhysicalLines` before command or parser validation, including when a limit is exceeded. It counts LF-delimited captured stdout and one final fragment if the capture does not end with LF. This count describes only the retained capture when output is incomplete. Rejected output keeps reported-name counts null and the observation inconclusive.

An empty read is stream EOF. On Linux only, EIO from the owned PTY master is treated as the platform's peer-closure convention. EIO on Darwin, from stderr or from another descriptor remains an I/O error. Success still requires both streams drained, exit status zero, all owned descriptors closed and the owned child reaped. EOF alone does not establish child exit. Cleanup failure, timeout, unknown output or changed identity stays inconclusive.

The inventory uses the existing strict text parser. The new report exports fixed inventory statements and counts. It compares the parsed result with the existing piped inventory internally and anchors that comparison to the unchanged baseline report hash. The earlier piped observation has no first-byte timing. The two commands run at different times, so service, cache and network state can differ. Matching or differing results do not isolate a transport cause.

## Separate diagnostic evidence

The helper writes only `safari-pty-inventory.json` in a separate output directory. Atomic checkpoints record execution as unconfirmed before each command starts. Write failure cannot rewrite baseline files or their outcomes.

The artifact name starts with `diagnostic-native-safari-pty-inventory`. The report format is `panelreply-safari-pty-inventory-v1`, with productTestCredit 0 and countedAsProductEvidence false. The release aggregate selects `release-*`, and its loader does not accept this diagnostic format. The original required gate and its exit decision remain intact.

Local controls use tiny Python children and injected outcomes. They cover PTY separation, no controlling terminal, EOF versus child exit, time and byte limits, startup/read/cleanup failures, exact name counting, safe unknown handling and baseline preservation. They execute no Apple command or native Safari session. Native PTY behavior remains pending the next CI artifact.

## Primary sources

- [Apple stdio manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/stdio.3.html) describes terminal-dependent buffering. This does not establish which buffering mechanism softwareupdate uses.
- [Python 3.12 subprocess](https://docs.python.org/3.12/library/subprocess.html) documents descriptor redirection, DEVNULL, close_fds and start_new_session.
- [Apple openpty manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/openpty.3.html) distinguishes descriptor allocation from login_tty's controlling-terminal setup.
- [Apple setsid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setsid.2.html) documents that a new session starts without a controlling terminal.
- [Apple ps keyword mapping](https://github.com/apple-oss-distributions/adv_cmds/blob/main/ps/keyword.c), [command rendering](https://github.com/apple-oss-distributions/adv_cmds/blob/main/ps/print.c), and [manual](https://github.com/apple-oss-distributions/adv_cmds/blob/main/ps/ps.1) support the names-only command. A reported name is not binary attestation.
- [Apple PTY read implementation](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/tty_dev.c) returns EOF after the peer disconnects and queued output drains.
- [Linux v6.11 terminal read implementation](https://github.com/torvalds/linux/blob/v6.11/drivers/tty/n_tty.c) returns EIO for a drained PTY whose peer has closed.

The softwareupdate inventory interface and observed output grammar retain the primary-source references and limits documented in `tests/safari_update_inventory.py`. This diagnostic introduces no new update command or permission mechanism.
