#!/usr/bin/env python3
"""
forge-service.py
ForgeRoot internal build-artifact processing service.

Developers upload a build artifact (tar.gz) containing source files and
a build.json manifest. The service extracts it, and can run a named
lint "plugin" against it. CI is additionally able to register new
plugins at runtime via /api/jobs/<id>/install_plugin, so teams can add
their own custom checks without a service redeploy.

Runs as the `forge` system account, listening on 0.0.0.0:8080.
"""
import importlib
import json
import os
import re
import secrets
import shutil
import tarfile
import uuid
from functools import wraps

from flask import Flask, jsonify, request

import jwt_util

APP_ROOT = "/opt/forge"
STAGING_ROOT = "/var/lib/forge/staging"
PLUGIN_DIR = os.path.join(APP_ROOT, "forge_plugins")
USERS_FILE = "/etc/forge/users.json"
ENV_FILE = "/etc/forge/service.env"

PLUGIN_NAME_RE = re.compile(r"^[a-zA-Z0-9_]+$")
PLUGIN_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_]+\.py$")

app = Flask(__name__)
JOBS = {}  # job_id -> dict(status, plugin, job_dir, output)


def _load_env():
    env = {}
    try:
        with open(ENV_FILE) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    except FileNotFoundError:
        pass
    return env


_ENV = _load_env()
APP_SECRET = _ENV.get("APP_SECRET", "")


def _load_users():
    try:
        with open(USERS_FILE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def _current_payload():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[len("Bearer "):]
    return jwt_util.decode(token, APP_SECRET)


def require_role(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            payload = _current_payload()
            if not payload or payload.get("role") not in allowed_roles:
                return jsonify({"error": "forbidden"}), 403
            request.forge_user = payload.get("sub")
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def _safe_extract(tar: tarfile.TarFile, dest: str):
    """Extract a tar archive while rejecting path traversal / absolute
    members and symlinks -- this check is correct and is NOT part of
    the intended vulnerability."""
    dest_abs = os.path.abspath(dest)
    for member in tar.getmembers():
        if member.issym() or member.islnk():
            raise ValueError(f"refusing to extract link member: {member.name}")
        member_path = os.path.abspath(os.path.join(dest_abs, member.name))
        if not member_path.startswith(dest_abs + os.sep) and member_path != dest_abs:
            raise ValueError(f"refusing to extract outside staging dir: {member.name}")
    tar.extractall(dest_abs)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")

    users = _load_users()
    user = users.get(username)
    if not user or user.get("password") != password:
        return jsonify({"error": "invalid credentials"}), 401

    token = jwt_util.encode(
        {"sub": username, "role": user.get("role", "user"), "exp": None},
        APP_SECRET,
        alg="HS256",
    )
    return jsonify({"token": token})


@app.route("/api/jobs", methods=["POST"])
@require_role("user", "ci")
def create_job():
    if "artifact" not in request.files:
        return jsonify({"error": "missing artifact"}), 400

    job_id = uuid.uuid4().hex
    job_dir = os.path.join(STAGING_ROOT, job_id)
    os.makedirs(job_dir, exist_ok=True)

    upload = request.files["artifact"]
    archive_path = os.path.join(job_dir, "artifact.tar.gz")
    upload.save(archive_path)

    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            _safe_extract(tar, job_dir)
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        return jsonify({"error": f"bad artifact: {exc}"}), 400

    manifest_path = os.path.join(job_dir, "build.json")
    try:
        with open(manifest_path) as f:
            manifest = json.load(f)
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        return jsonify({"error": f"missing/invalid build.json: {exc}"}), 400

    plugin = manifest.get("plugin", "")
    if not PLUGIN_NAME_RE.match(plugin):
        shutil.rmtree(job_dir, ignore_errors=True)
        return jsonify({"error": "invalid plugin name"}), 400

    JOBS[job_id] = {
        "status": "queued",
        "plugin": plugin,
        "job_dir": job_dir,
        "owner": request.forge_user,
        "output": None,
    }
    return jsonify({"job_id": job_id, "status": "queued"})


@app.route("/api/jobs/<job_id>/run", methods=["POST"])
@require_role("user", "ci")
def run_job(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404

    try:
        module = importlib.import_module(f"forge_plugins.{job['plugin']}")
        output = module.run(job["job_dir"])
    except Exception as exc:
        job["status"] = "error"
        job["output"] = str(exc)
        return jsonify({"status": "error", "output": job["output"]}), 500

    job["status"] = "finished"
    job["output"] = output
    return jsonify({"status": "finished", "output": output})


@app.route("/api/jobs/<job_id>", methods=["GET"])
@require_role("user", "ci")
def job_status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404
    return jsonify({
        "status": job["status"],
        "plugin": job["plugin"],
        "output": job["output"],
    })


@app.route("/api/jobs/<job_id>/install_plugin", methods=["POST"])
@require_role("ci")
def install_plugin(job_id):
    """
    Lets the CI pipeline register a new team-specific plugin without a
    service redeploy. Restricted to the `ci` role since this writes
    directly into the trusted plugin namespace that every job executes
    out of.
    """
    data = request.get_json(silent=True) or {}
    filename = data.get("filename", "")
    source = data.get("source", "")

    if not PLUGIN_FILENAME_RE.match(filename):
        return jsonify({"error": "invalid plugin filename"}), 400

    dest = os.path.join(PLUGIN_DIR, filename)
    with open(dest, "w") as f:
        f.write(source)

    return jsonify({"status": "installed", "filename": filename})


if __name__ == "__main__":
    os.makedirs(STAGING_ROOT, exist_ok=True)
    app.run(host="0.0.0.0", port=8080)
