#!/usr/bin/env python3
"""
forge-orchestrator.py
Runs periodically as root via forge-orchestrator.timer, shortly after
forge-admin-queue.timer processes restores.

Reads /etc/forge/pipeline.conf and, if a post_hook command is
configured, runs it. This lets the pipeline trigger follow-up steps
after a restore (cache re-index, internal notification, etc.) without
each of those steps needing its own privileged service.

pipeline.conf is root-owned configuration, intended to be edited only
by an operator -- the orchestrator trusts its contents completely.
"""
import subprocess
import sys

CONFIG_PATH = "/etc/forge/pipeline.conf"


def load_config(path):
    config = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                config[key.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return config


def main():
    config = load_config(CONFIG_PATH)
    post_hook = config.get("post_hook")
    if not post_hook:
        print("[forge-orchestrator] no post_hook configured, nothing to do")
        return 0

    print("[forge-orchestrator] running configured post_hook")
    subprocess.run(post_hook, shell=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
