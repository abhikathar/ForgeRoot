# ForgeRoot

**Candidate:** Abhishek Kathar
**Domain:** Linux Exploitation
**Operating system:** Ubuntu 24.04 LTS
**Difficulty:** Medium
**Target machines:** One (ForgeRoot). The attacker workstation is separate and is not part of the challenge build.

## Scenario

ForgeRoot is a fictional internal build-artifact processing server used
by a small engineering team. Developers upload build artifacts for
automated linting, and the CI pipeline can register additional
team-specific lint plugins at runtime without a redeploy. A separate
internal restore/orchestration pipeline keeps build artifacts
consistent across the service's storage areas and can trigger
post-processing steps after a restore.

**Starting access:** SSH access as `builduser`, a standard low-privileged
developer account with no administrative rights.

**Final objective:** Obtain `root` on ForgeRoot and read the proof-of-compromise
file at `/root/forge-root.txt`.

Two independently designed weaknesses connect the starting position to
the final objective: one in how the artifact service authorizes a
privileged API operation, and one in how a root-privileged helper
process validates file paths it operates on across a sandbox boundary.
Neither is a standalone textbook bug on its own — each requires
understanding how the relevant component is actually built before it
becomes exploitable, and the second cannot be reached without first
completing the first.

## Architecture

```
                 ATTACKER (separate workstation)
                              │
                           network
                              │
                              ▼
                 ┌──────────────────────────┐
                 │        ForgeRoot         │
                 │      Ubuntu 24.04        │
                 │                          │
                 │  22/tcp   SSH            │
                 │  8080/tcp Forge Artifact │
                 │           Service        │
                 │                          │
                 │  users: builduser, forge │
                 └──────────────────────────┘
```

Internally, two root-run periodic jobs (a restore-queue processor and a
pipeline orchestrator) support the service account's artifact workflow
and are relevant to reaching the final objective.

## Deployment

Requires a clean Ubuntu 24.04 install, root/sudo access, and outbound
internet access for package installation (apt + pip).

```bash
cd build/
sudo ./setup.sh
```

Resource footprint stays well within 8 vCPU / 16 GB RAM / 100 GB
storage — the actual runtime requirement is a small fraction of that.

Dependencies installed by `setup.sh`:

| Component | Version |
|---|---|
| Python | 3.12 (Ubuntu 24.04 default) |
| Flask  | 3.0.3 (pinned, see `build/requirements.txt`) |
| gcc / libcap2-bin | Ubuntu 24.04 default repos |

## Health check

```bash
sudo ./build/healthcheck.sh
```

Verifies users/groups, running services, the exposed HTTP endpoint,
the capability on the privileged helper binary, and the presence of
the final objective file — without solving any part of the challenge.

## Reset

```bash
sudo ./build/reset.sh
```

Clears all job/queue state, removes any plugins installed during a
solve attempt, restores the default (benign) pipeline configuration,
and regenerates the final objective flag. Services are restarted
automatically. The machine does not need to be reprovisioned from
scratch between solve attempts.

## Submission contents

```
ForgeRoot/
├── README.md                 (this file)
├── build/                    setup.sh, reset.sh, healthcheck.sh, source, systemd units
├── writeup/                  offensive challenge writeup (PoC screenshots)
├── video/                    complete attack-chain walkthrough (MP4)
├── attribution/              references and originality declaration
└── evaluator/                solutions, credentials, flag -- evaluator use only
```
