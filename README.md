<h1 align="center">ForgeRoot</h1>

<p align="center"><strong>A Linux privilege escalation lab built around a continuous integration server</strong></p>

<p align="center">
  Ubuntu 24.04 LTS &nbsp;·&nbsp; Medium difficulty &nbsp;·&nbsp; One target VM &nbsp;·&nbsp; Two security findings
</p>

<p align="center">
  <a href="#lab-design">Lab design</a> &nbsp;·&nbsp;
  <a href="#validation">Validation</a> &nbsp;·&nbsp;
  <a href="#research-findings">Findings</a> &nbsp;·&nbsp;
  <a href="#technical-report">Technical report</a>
</p>

---

**How much control can a developer have over a build server when the web service runs without root privileges?**

I built ForgeRoot to explore that question. In this fictional engineering team, developers submit build artifacts for linting. The CI service supports team-specific plugins, and scheduled jobs restore files and run post-processing tasks. Each component has a different responsibility, but they share files and configuration.

The challenge starts with an ordinary developer account. The goal is to demonstrate root access on the target VM and explain which security controls should have prevented it.

> [!WARNING]
> ForgeRoot is intentionally vulnerable. Use it only for authorized research and training on an isolated, disposable VM. Keep it off public networks and away from production systems. The lab credentials are public. Never reuse them.

## Lab design

The target runs on a single Ubuntu VM. The test workstation is separate. The diagram shows the application's normal workflow.

```mermaid
flowchart TD
    D["Developer"] -->|Submits a build| A["Flask artifact service"]
    A -->|Runs checks| L["Python lint plugins"]
    A -->|Stores jobs| S["Artifact storage"]
    T["systemd timers"] --> R["C restore worker"]
    T --> P["Python pipeline orchestrator"]
    R -->|Restores files| S
    P -->|Reads settings| C["Pipeline configuration"]
```

| Component | What I built | Security question |
| --- | --- | --- |
| Artifact service | A Flask API for submitting and managing build jobs | Who can approve changes to executable plugins? |
| Plugin framework | Python checks that run under a dedicated service account | What can a plugin access while it runs? |
| Restore worker | A C helper that processes queued file restores | Can a restore affect files outside its assigned storage? |
| Pipeline orchestrator | A scheduled Python process that handles post-processing | Who can change the settings a privileged job trusts? |
| Lab automation | Bash scripts for deployment, health checks and reset | Can the result be reproduced from a clean starting state? |

## Validation

**All 12 deployment checks passed** in the recorded run. These checks confirm that the exercise starts in the intended state, including permissions deliberately granted for the lab.

| Area | What the health check verified | Result |
| --- | --- | ---: |
| Accounts | Developer account, group, membership and service account | 4/4 |
| Availability | Web service, two timers and HTTP health response | 4/4 |
| Configuration | Restore worker capability and service environment file | 2/2 |
| Proof file | File presence and permissions | 2/2 |

I reset the lab before the final run to clear earlier jobs, remove added plugins, restore the default configuration and regenerate the proof file. I then tested the full scenario separately from the deployment checks.

## Research findings

<details>
<summary><strong>Show findings, impact and recommended fixes</strong> · Spoilers</summary>

### FR-01 · Plugin authorization

The API checked the role in a JSON Web Token (JWT) without consistently verifying its signature. As a result, a role claim could authorize an unapproved plugin to run under the service account.

**Recommended fix.** Verify the token before trusting its claims. Enforce plugin approval separately from ordinary job submission and restrict execution to approved releases.

### FR-02 · Restore destination validation

The restore worker checked the supplied path as text. A symbolic link could cause the actual destination to differ from the approved path. This put configuration used by a privileged job within reach of the restore workflow.

**Recommended fix.** Constrain file access to the intended directory during the write, reduce the worker's Linux capabilities and protect administrative settings from changes by the service account.

### Recorded outcome

The final process retained the service account's real user ID while its effective user ID was **0**. I confirmed that it could read the root-only proof file.

The key lesson was to review every input a privileged job consumes. Checking the account that starts the web service alone would have missed the risk.

These recommendations describe changes for a hardened build. The recorded run tested the intentionally vulnerable version.

</details>

## Repository guide

| Path | Contents |
| --- | --- |
| [`build/`](build/) | Setup, health checks, reset scripts, dependencies and default configuration |
| [`build/service/`](build/service/) | Flask application, token handling and plugin package |
| [`build/binaries/`](build/binaries/) | C restore worker and Python orchestrator |
| [`build/systemd/`](build/systemd/) | Three service units and two timers |
| [`attribution/REFERENCES.md`](attribution/REFERENCES.md) | Project origins, technical references and third-party components |
| `evaluator/` | Evaluator notes, credentials and complete solution |
| [`writeup/`](writeup/) | Illustrated lab report |

## Technical report

**[ForgeRoot — Linux Privilege Escalation Lab (PDF)](writeup/ForgeRoot-Lab-Writeup.pdf)**  
15 pages · 12 screenshots · Architecture, implementation, evidence, impact and remediation

The report and evaluator notes reveal the complete solution. If you want to attempt the challenge independently, save both for afterward.

---

**Abhishek Kathar** · `4bh1.k`  
[GitHub](https://github.com/abhikathar) · [LinkedIn](https://www.linkedin.com/in/abhishek-kathar-sec/)
