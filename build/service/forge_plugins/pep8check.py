"""
Built-in plugin: pep8check

Walks the uploaded job's Python source files and reports lines over
99 characters and trailing whitespace. Deliberately simple -- this is
a demo/reference plugin shipped with ForgeRoot, not a real linter.
"""
import os


def run(job_dir: str) -> str:
    findings = []
    for root, _dirs, files in os.walk(job_dir):
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(root, name)
            try:
                with open(path, "r", errors="replace") as fh:
                    for lineno, line in enumerate(fh, start=1):
                        if len(line.rstrip("\n")) > 99:
                            findings.append(f"{name}:{lineno}: line too long")
                        if line.rstrip("\n") != line.rstrip():
                            findings.append(f"{name}:{lineno}: trailing whitespace")
            except OSError:
                continue

    if not findings:
        return "pep8check: no issues found"
    return "pep8check: " + "; ".join(findings)
