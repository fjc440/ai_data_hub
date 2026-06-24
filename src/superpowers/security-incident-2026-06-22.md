# Ubuntu Build Failure Security Incident

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:systematic-debugging` for investigation and
> `superpowers:verification-before-completion` before declaring containment complete.

**Goal:** Record the investigation of intermittent Vite/esbuild `EPIPE` failures and safely
contain the confirmed host-level persistence without deleting forensic evidence.

**Architecture:** Preserve suspect files and metadata in a root-owned quarantine directory,
disable their cron entry, stop only the identified malicious process tree, and verify that the
persistence does not return. Do not stop business containers, isolate the host network, or treat
containment as full remediation.

**Tech Stack:** Ubuntu 20.04, systemd, cron, auditd, Docker Compose, Node.js, Vite, esbuild.

---

## Scope

- Host: `ubuntu@10.106.36.35`
- Project: `/home/ubuntu/Desktop/vertical_ai/ai-data-hub-v1`
- Investigation date: 2026-06-22, Asia/Shanghai
- Containment scope: malicious cron persistence and associated hidden executable
- Explicitly excluded: deleting evidence, rebuilding the host, rotating credentials, stopping
  business services, or network-isolating the host

## Reported Symptom

`npm run build` failed consistently at changing source files:

```text
[vite:esbuild] The service was stopped: write EPIPE
```

Redirecting all build output to a file did not change the failure. The warning volume was therefore
not the cause.

## Investigation Evidence

### Build environment

- Ubuntu 20.04.6 LTS, kernel `5.15.0-139-generic`
- Node.js `v22.23.0`
- npm `10.9.8`
- Vite `5.4.21`
- esbuild `0.21.5`, forced by the project `overrides`
- Approximately 459 GiB memory was available during the failure
- No matching OOM-killer or kernel segfault event occurred during the reproduced failures

### Reproduction

Two traced builds failed after transforming different files:

```text
✓ 853 modules transformed.
[vite:esbuild] The service was stopped: write EPIPE
file: src/lib/utils/onedrive-file-picker.ts
```

```text
✓ 1191 modules transformed.
[vite:esbuild] The service was stopped: write EPIPE
file: src/lib/workers/kokoro.worker.ts?worker
```

Changing failure files showed that source contents were not the trigger.

### Process termination

`strace` recorded the esbuild service receiving an external `SIGTERM` from a root-owned process.
An audit rule limited to `kill`, `tkill`, and `tgkill` then captured the exact command:

```text
proctitle=pkill -f linux
opid=<esbuild pid>
ocomm=esbuild
uid=root
comm=pkill
exe=/usr/bin/pgrep
```

The esbuild binary path contains:

```text
node_modules/vite/node_modules/@esbuild/linux-x64/bin/esbuild
```

Therefore `pkill -f linux` matched `linux-x64` and terminated esbuild. Vite subsequently attempted
to write to the closed service pipe and reported `EPIPE`.

### Persistence

The process chain was:

```text
cron -> /usr/lib/.apt-cacher-dd2a -> /tmp/sh.0 -> pkill -f linux
```

Persistence was found in `/etc/cron.d/apt-compat`:

```cron
@reboot root /usr/lib/.apt-cacher-dd2a >/dev/null 2>&1
* * * * * root _pf=/var/run/.dpkg_journal.pid;_alive=0;...;/usr/lib/.apt-cacher-dd2a >/dev/null 2>&1
```

Neither `/etc/cron.d/apt-compat` nor `/usr/lib/.apt-cacher-dd2a` belongs to a dpkg package.
Both files had the immutable (`i`) filesystem attribute set, preventing removal or renaming until
the attribute was cleared.

Observed SHA-256 hashes:

```text
01e141a0f03f08a4053376ccb8aab934abc1ba94986e93ec44656ff53cf340c5  /usr/lib/.apt-cacher-dd2a
2b2a8b6f1ada3aa18ed09726a8824145b1165fffb6c66bfae135639a30b20eaf  /tmp/sh.0
```

`/tmp/sh.0` was transient and had already disappeared during later inspection. The hidden
`.apt-cacher-dd2a` binary and cron persistence remained.

## Timeline

- 2026-06-11: Monitoring Docker containers and `monitoring-stack.service` were created.
- 2026-06-15 05:10:39: `/usr/lib/.apt-cacher-dd2a` was written.
- 2026-06-15 05:11:01: `/etc/cron.d/apt-compat` was modified.
- 2026-06-22: esbuild termination and the `pkill -f linux` command were captured.

The monitoring stack predates the persistence by four days. Official Grafana, Prometheus, Loki,
Tempo, OpenTelemetry Collector, node-exporter, and cAdvisor images do not explain a root cron entry
or hidden executable on the host. A separate privileged script or host compromise remains the
likely source.

## Endpoint Protection Correlation

The host runs SentinelOne, Symantec Agent for Linux, and Malwarebytes for Linux. Targeted log and
process inspection established:

- Malwarebytes daemon `mbdaemon.service` is active.
- Its ARS plugin executable is
  `/usr/share/mblinux/plugins/epa.linux.plugin.ars/epa.linux.plugin.ars`.
- `mbdaemon` reports `plugin epa.linux.plugin.ars crashed, restarting` approximately once per
  minute.
- Audit records show `pkill -f linux` terminating an ARS process because the ARS executable path
  contains the word `linux`.
- The same overly broad command terminates esbuild because its path contains `linux-x64`.
- The command originates from `/tmp/sh.0`, not from the Malwarebytes plugin.

Therefore Malwarebytes is not the source of the process-killing rule. It is another victim of the
same malicious script. Disabling endpoint protection would remove defensive coverage without
removing the persistence.

## Monitoring Stack

The monitoring stack runs through Docker Compose and uses these containers:

- `grafana/grafana:11.1.0`
- `prom/prometheus:latest`
- `grafana/loki:latest`
- `grafana/tempo:latest`
- `otel/opentelemetry-collector-contrib:latest`
- `prom/node-exporter:latest`
- `gcr.io/cadvisor/cadvisor:v0.49.1`

Stopping these containers does not remove the malicious cron persistence and is not required for
the targeted containment.

## Containment Plan

- [x] **Step 1: Record evidence and hashes in this document**
- [x] **Step 2: Create a root-owned, mode `0700` quarantine directory**
- [x] **Step 3: Copy suspect files and metadata into quarantine**
- [x] **Step 4: Rename `/etc/cron.d/apt-compat` out of cron's active path**
- [x] **Step 5: Stop `/usr/lib/.apt-cacher-dd2a` and its active descendants**
- [x] **Step 6: Wait longer than one cron interval and verify no respawn**
- [x] **Step 7: Run a full npm build and verify esbuild is not externally terminated**

Quarantine directory:

```text
/root/incident-quarantine-20260622-154920
```

The directory contains copied evidence, original files moved from active paths, pre-containment
process output, filesystem attributes, hashes, package ownership checks, and the relevant journal
window.

### Containment execution

At 2026-06-22 15:49 CST:

1. Created `/root/incident-quarantine-20260622-154920` with mode `0700`.
2. Preserved file metadata, SHA-256 hashes, cron contents, dpkg ownership results, process output,
   filesystem attributes, and the relevant journal window.
3. Copied both suspect files into quarantine before modifying the active paths.
4. Recorded that both active files had the immutable (`i`) attribute.
5. Cleared only the immutable attribute from the two active files.
6. Moved `/etc/cron.d/apt-compat` out of `/etc/cron.d`.
7. Moved `/usr/lib/.apt-cacher-dd2a` out of `/usr/lib`.
8. Issued targeted termination checks for `/tmp/sh.0` and processes whose executable resolved to
   the quarantined hidden binary. No matching persistent process was reported at that checkpoint.

No monitoring or business containers were stopped.

### Verification interruption

The SSH session was closed by the remote host while waiting longer than one cron interval. The host
continued responding to ICMP and TCP port 22 accepted connections, but subsequent SSH attempts were
closed before key exchange:

```text
kex_exchange_identification: Connection closed by remote host
```

Consequently, the following claims have **not** been verified:

- The cron file and hidden binary remain absent after one full cron interval.
- No secondary persistence mechanism recreated them.
- A fresh Vite build completes without esbuild receiving `SIGTERM`.
- The SSH disconnect was unrelated to the containment action.

Console or restored SSH access is required before containment can be considered verified.

### Persistence respawn

After SSH access was restored at 2026-06-22 16:00 CST:

- `/etc/cron.d/apt-compat` had been recreated at 15:50 and marked immutable again.
- The recreated cron pointed to `/var/lib/.libpam-auth-b6d4`.
- `/var/lib/.libpam-auth-b6d4` had the same SHA-256 hash as the original hidden binary:
  `01e141a0f03f08a4053376ccb8aab934abc1ba94986e93ec44656ff53cf340c5`.
- `/tmp/sh.0` appeared transiently at 16:00 and disappeared before it could be copied.
- PID `1487287` remained alive with its executable resolving to the quarantined original binary,
  despite its command line masquerading as `/usr/libexec/packagekitd`.

The running process retained its executable after the file move and recreated persistence under a
new path. A second containment pass must terminate PID `1487287` before removing the regenerated
cron and binary.

### Second containment pass

The second pass preserved `/proc/1487287` metadata, socket output, the regenerated cron, the
regenerated binary, and its PID file. It then:

1. Sent `SIGTERM` specifically to PID `1487287`.
2. Confirmed that PID `1487287` exited without requiring `SIGKILL`.
3. Removed the immutable attribute from the regenerated active files.
4. Moved `/etc/cron.d/apt-compat`, `/var/lib/.libpam-auth-b6d4`, and
   `/var/run/.dpkg_journal.pid` into the quarantine directory.
5. Verified that `/tmp/sh.0` was absent.

The regenerated `/var/lib/.libpam-auth-b6d4` had the same SHA-256 hash as the original hidden
binary:

```text
01e141a0f03f08a4053376ccb8aab934abc1ba94986e93ec44656ff53cf340c5
```

No public search result was found for either preserved SHA-256 hash. The samples were not uploaded
to a third-party analysis service.

## Verified Causality

The stored audit evidence records this event:

```text
proctitle=pkill -f linux
opid=3184367
ocomm=esbuild
a1=SIGTERM
ppid=3184812
pid=3185053
uid=root
comm=pkill
exe=/usr/bin/pgrep
```

The parent PID `3184812` was recorded with:

```text
proctitle=/tmp/sh.0 -c exec '/tmp/sh.0' "$@" /tmp/sh.0
```

This proves that `/tmp/sh.0` invoked `pkill -f linux`, which sent `SIGTERM` to esbuild. The esbuild
service pipe then closed and Vite reported `write EPIPE`.

The same `pkill -f linux` invocation sent `SIGTERM` to Malwarebytes ARS because its executable path
also contains `linux`. After terminating PID `1487287`, the ARS plugin kept the same PID from
16:03:37 for more than 17 minutes, and `mbdaemon` logged no further `crashed, restarting` events
after 16:03:38.

## Build Verification

After the second containment pass:

1. A direct `vite build` transformed all `6141` modules and reached `rendering chunks`.
2. It no longer failed with `EPIPE`.
3. It then failed separately at the Node.js default heap limit near 4 GiB:

```text
FATAL ERROR: Ineffective mark-compacts near heap limit
Allocation failed - JavaScript heap out of memory
```

4. A full build with an 8 GiB Node heap completed successfully:

```bash
NODE_OPTIONS=--max-old-space-size=8192 npm run build
```

Observed result:

```text
✓ built in 4m 55s
Wrote site to "build"
✔ done
exit code: 0
```

The intermittent EPIPE and the deterministic Node heap OOM are separate failures. Warning output
caused neither failure.

## Final Containment Verification

More than 17 minutes after the second containment pass:

- `/etc/cron.d/apt-compat` remained absent.
- `/usr/lib/.apt-cacher-dd2a` remained absent.
- `/var/lib/.libpam-auth-b6d4` remained absent.
- `/var/run/.dpkg_journal.pid` remained absent.
- `/tmp/sh.0` remained absent.
- No process executable matched the quarantined names.
- SentinelOne, Symantec, and Malwarebytes services were left enabled and running.

## Rollback

Containment is reversible while the evidence remains intact:

```bash
sudo cp -a <quarantine>/apt-compat /etc/cron.d/apt-compat
sudo chmod 0644 /etc/cron.d/apt-compat
```

The hidden executable must not be restarted as part of normal rollback. Restoring it would
reintroduce the confirmed process-killing behavior.

## Residual Risk

This action is containment, not eradication. Root-level persistence means the host and all secrets
used on it must remain untrusted. Full remediation requires host isolation, credential rotation,
forensic review, and rebuilding from trusted media.
