# Attribution and Originality Declaration

## Originality declaration

ForgeRoot -- the scenario, the `forge-service.py` application, the
`jwt_util.py` token helper, the `forge-admin` restore-queue processor,
the `forge-orchestrator.py` pipeline trigger, and the specific two-stage
attack chain connecting them -- was designed and implemented from
scratch for this assessment by the candidate. No box, application, or
solve path from Hack The Box, TryHackMe, VulnHub, PortSwigger Web
Security Academy, or any other third-party platform was copied or
adapted.

## Technique classes referenced for inspiration (not copied material)

These are general, well-documented vulnerability *classes*; the
concrete code, scenario, and chain implementing them here are original:

- JWT `alg: none` signature-bypass class of vulnerabilities -- a
  long-documented category in token-based authentication (general
  industry awareness, e.g. Auth0's and OWASP's write-ups on JWT
  algorithm confusion). No specific CVE, exploit, or challenge was
  copied.
- Linux capabilities (`CAP_DAC_OVERRIDE`) as a least-privilege
  alternative to SUID/setuid root helpers -- standard Linux
  capabilities documentation (`man 7 capabilities`).
- TOCTOU / symlink-following path validation mistakes in privileged
  helper tools -- a general, well-known class of Linux privilege
  escalation bug pattern, independently implemented here.

## Third-party components used as-is

- Flask 3.0.3 (BSD-3-Clause), used only as the HTTP framework for the
  legitimate parts of the service. Application logic, routes, and the
  vulnerable authorization/token code are original.
- Standard Ubuntu 24.04 base packages (Python 3, gcc, libcap2-bin).

## Tools assumed/recommended for solving (not included in the build)

- `curl`, `nc`/`ncat`, `nmap` -- standard evaluator-side tooling, not
  part of the target machine.
