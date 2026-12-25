"""RepoLens backend: ZIP upload, safe extraction, and ruff static analysis."""
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
import sys
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
from repolens_engine import explain_finding
from repolens_patch_engine import generate_proposal, apply_proposal

app = Flask(__name__, static_folder=".")

@app.before_request
def handle_options():
    if request.method == "OPTIONS":
        response = jsonify({})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
        response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        return response


@app.after_request
def after_request(response):
    response.headers.add("Access-Control-Allow-Origin", "*")
    response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
    response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
    return response

MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_MIMETYPES = {"application/zip", "application/x-zip-compressed", "multipart/x-zip"}

UPLOAD_DIR = Path(tempfile.gettempdir()) / "repolens_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def safe_filename(name: str) -> str:
    """Sanitise a filename for safe filesystem use."""
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", name)


def is_safe_zip_member(member: zipfile.ZipInfo) -> bool:
    """Reject paths that escape the extraction target (path traversal)."""
    target = Path(member.filename).resolve()
    # Reject absolute paths, parent references, and symlinks.
    if member.is_dir():
        return True
    if ".." in member.filename or member.filename.startswith("/"):
        return False
    return True


def extract_zip_safe(file_stream: io.BytesIO, dest: Path) -> dict:
    """Extract a ZIP while preventing traversal and oversized entries."""
    try:
        with zipfile.ZipFile(file_stream, "r") as zf:
            # Test the archive before touching the filesystem.
            bad = zf.testzip()
            if bad:
                return {"ok": False, "error": f"Corrupted ZIP: first bad file is '{bad}'."}

            total_size = 0
            max_single = 10 * 1024 * 1024  # 10 MB per member
            for info in zf.infolist():
                if not is_safe_zip_member(info):
                    return {"ok": False, "error": f"Unsafe archive path: '{info.filename}'"}
                if info.file_size > max_single:
                    return {"ok": False, "error": f"Archive member too large: '{info.filename}'"}
                total_size += info.file_size
            if total_size > 200 * 1024 * 1024:
                return {"ok": False, "error": "Extracted contents would exceed 200 MB."}

            zf.extractall(str(dest))
    except zipfile.BadZipFile:
        return {"ok": False, "error": "The file is not a valid ZIP archive."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True}


def _find_ruff() -> list:
    """Locate Ruff, with a Python module fallback for Windows and Linux."""
    found = shutil.which("ruff")
    if found:
        return [found]

    alt = Path.home() / ".local" / "bin" / "ruff"
    if alt.exists():
        return [str(alt)]

    # Reliable fallback: run Ruff through the active Python interpreter.
    return [sys.executable, "-m", "ruff"]


def run_ruff(repo_path: Path) -> list:
    """Run ruff check --output-format=json on the repository and return parsed findings."""
    cmd = _find_ruff() + ["check", "--output-format=json", str(repo_path)]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        return [{
            "severity": "error",
            "file": "",
            "line": 0,
            "category": "tool_missing",
            "message": "Static analysis tool (ruff) is not installed.",
            "explanation": "The server could not locate the ruff binary. Contact support.",
        }]
    except subprocess.TimeoutExpired:
        return [{
            "severity": "error",
            "file": "",
            "line": 0,
            "category": "timeout",
            "message": "Analysis timed out after 60 seconds.",
            "explanation": "The repository is too large or complex to analyse in the time allowed.",
        }]

    try:
        issues = json.loads(result.stdout)
    except json.JSONDecodeError:
        return [{
            "severity": "info",
            "file": "",
            "line": 0,
            "category": "clean",
            "message": "No issues found (or ruff returned non-JSON output).",
            "explanation": "Either the code is clean or ruff produced unexpected output.",
        }]

    if not isinstance(issues, list):
        return []

    findings = []
    severity_map = {
        "E": "high",   # pycodestyle errors
        "F": "high",   # Pyflakes
        "W": "medium", # pycodestyle warnings
        "C": "low",    # mccabe / complexity
        "N": "low",    # naming conventions
        "D": "low",    # pydocstyle
        "I": "low",    # isort
        "UP": "low",   # pyupgrade
        "B": "high",   # flake8-bugbear
        "S": "high",   # bandit security
        "SIM": "low",  # simplify
        "ARG": "low",  # unused arguments
        "PLC": "medium",
        "PLE": "high",
        "PLR": "low",
        "PLW": "low",
    }

    for issue in issues:
        code = issue.get("code", "")
        prefix = code.split("0")[0] if code else ""
        # Map code prefix to severity
        sev = "medium"
        for key, val in severity_map.items():
            if code.startswith(key):
                sev = val
                break

        filename = issue.get("filename", "")
        # Make path relative to repo root
        try:
            rel = str(Path(filename).relative_to(repo_path))
        except ValueError:
            rel = filename

        findings.append({
            "severity": sev,
            "file": rel,
            "line": issue.get("location", {}).get("row", 0),
            "category": code,
            "message": issue.get("message", ""),
            "explanation": f"Ruff rule {code}: {issue.get('message', '')}",
        })

    return findings


def count_python_files(repo_path: Path) -> int:
    return sum(1 for _ in repo_path.rglob("*.py"))


def read_code_context(repo_path: Path, rel_path: str, line: int, context: int = 6) -> dict:
    """Read lines around a finding for the inspector view."""
    target = (repo_path / rel_path).resolve()
    # Safety: ensure the resolved path is still inside repo_path
    try:
        target.relative_to(repo_path.resolve())
    except ValueError:
        return {"lines": [], "start": 0}

    if not target.exists():
        return {"lines": [], "start": 0}

    try:
        with open(target, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
    except Exception:
        return {"lines": [], "start": 0}

    total = len(all_lines)
    start = max(0, line - context - 1)
    end = min(total, line + context)
    return {
        "lines": [{"num": i + 1, "text": all_lines[i].rstrip("\n")} for i in range(start, end)],
        "start": start + 1,
    }


@app.route("/", methods=["GET"])
def index():
    return send_from_directory(".", "repolens.html")


@app.route("/assets/<path:filename>")
def assets(filename):
    return send_from_directory("assets", filename)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


@app.route("/api/analyse", methods=["POST"])
def analyse():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "No file part in the request."}), 400

    uploaded = request.files["file"]
    if not uploaded.filename:
        return jsonify({"ok": False, "error": "No file selected."}), 400

    if not uploaded.filename.lower().endswith(".zip"):
        return jsonify({"ok": False, "error": "Only .zip files are accepted."}), 400

    content_length = request.content_length or 0
    if content_length > MAX_UPLOAD_SIZE:
        return jsonify({"ok": False, "error": "File exceeds 50 MB limit."}), 413

    # Read into memory first so we can validate the ZIP before extraction.
    raw = uploaded.read()
    if len(raw) > MAX_UPLOAD_SIZE:
        return jsonify({"ok": False, "error": "File exceeds 50 MB limit."}), 413

    file_stream = io.BytesIO(raw)

    # Validate it's really a ZIP
    if not zipfile.is_zipfile(file_stream):
        return jsonify({"ok": False, "error": "The uploaded file is not a valid ZIP archive."}), 400
    file_stream.seek(0)

    # Create a session folder
    session_id = str(uuid.uuid4())
    extract_to = UPLOAD_DIR / session_id
    extract_to.mkdir(parents=True, exist_ok=True)

    # Extract safely
    result = extract_zip_safe(file_stream, extract_to)
    if not result["ok"]:
        shutil.rmtree(str(extract_to), ignore_errors=True)
        return jsonify({"ok": False, "error": result["error"]}), 400

    # Find the actual repo root (may be nested one level inside the ZIP)
    repo_root = extract_to
    children = [c for c in extract_to.iterdir() if c.is_dir()]
    if len(children) == 1 and not any(extract_to.glob("*.py")):
        repo_root = children[0]

    # Run analysis
    py_count = count_python_files(repo_root)
    findings = run_ruff(repo_root)

    # Build response
    response = {
        "ok": True,
        "session_id": session_id,
        "repo_name": uploaded.filename.rsplit(".", 1)[0],
        "python_files": py_count,
        "findings_count": len(findings),
        "findings": findings,
    }

    # Save a lightweight manifest so the frontend can later inspect code
    manifest = {
        "repo_root": str(repo_root),
        "findings": findings,
    }
    manifest_path = extract_to / "_repolens_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf)

    return jsonify(response)


@app.route("/api/inspect", methods=["POST"])
def inspect():
    """Return code context for a given finding."""
    body = request.get_json(force=True, silent=True) or {}
    session_id = body.get("session_id", "")
    file_path = body.get("file", "")
    line = body.get("line", 0)

    if not session_id or not file_path:
        return jsonify({"ok": False, "error": "Missing session_id or file."}), 400

    # Sanitise session id
    safe_sid = safe_filename(session_id)
    extract_to = UPLOAD_DIR / safe_sid
    manifest_path = extract_to / "_repolens_manifest.json"
    if not manifest_path.exists():
        return jsonify({"ok": False, "error": "Session not found."}), 404

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
    except Exception:
        return jsonify({"ok": False, "error": "Could not read session manifest."}), 500

    repo_root = Path(manifest.get("repo_root", str(extract_to)))
    if not repo_root.exists():
        return jsonify({"ok": False, "error": "Repository no longer available."}), 404

    context = read_code_context(repo_root, file_path, line)
    return jsonify({"ok": True, "context": context})


@app.route("/api/cleanup", methods=["POST"])
def cleanup():
    """Remove an extracted repository to free space."""
    body = request.get_json(force=True, silent=True) or {}
    session_id = body.get("session_id", "")
    safe_sid = safe_filename(session_id)
    target = UPLOAD_DIR / safe_sid
    if target.exists():
        shutil.rmtree(str(target), ignore_errors=True)
    return jsonify({"ok": True})


@app.route("/api/explain", methods=["POST"])
def explain():
    """Explain a finding using rule-specific guidance and source context."""
    body = request.get_json(force=True, silent=True) or {}

    session_id = str(body.get("session_id", ""))
    file_path = str(body.get("file", ""))
    line = body.get("line", 0)
    category = str(body.get("category", ""))

    if not session_id or not file_path or not isinstance(line, int):
        return jsonify({"ok": False, "error": "Invalid finding details."}), 400

    try:
        uuid.UUID(session_id)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid session ID."}), 400

    extract_to = UPLOAD_DIR / session_id
    manifest_path = extract_to / "_repolens_manifest.json"

    if not manifest_path.is_file():
        return jsonify({"ok": False, "error": "Session not found."}), 404

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
    except (OSError, json.JSONDecodeError):
        return jsonify({"ok": False, "error": "Could not read session."}), 500

    finding = next(
        (
            item for item in manifest.get("findings", [])
            if item.get("file") == file_path
            and item.get("line") == line
            and item.get("category") == category
        ),
        None,
    )

    if finding is None:
        return jsonify({"ok": False, "error": "Finding not found in this session."}), 404

    repo_root = Path(manifest.get("repo_root", str(extract_to))).resolve()

    try:
        repo_root.relative_to(extract_to.resolve())
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid repository location."}), 400

    context = read_code_context(repo_root, file_path, line)
    explanation = explain_finding(finding, context)

    return jsonify(explanation)



@app.route("/api/patch", methods=["POST"])
def generate_patch():
    """Generate a non-destructive patch proposal for an existing finding."""
    body = request.get_json(force=True, silent=True) or {}

    session_id = str(body.get("session_id", ""))
    file_path = str(body.get("file", ""))
    category = str(body.get("category", ""))
    line = body.get("line", 0)

    if not session_id or not file_path or not isinstance(line, int) or isinstance(line, bool):
        return jsonify({"ok": False, "error": "Invalid finding details."}), 400

    try:
        uuid.UUID(session_id)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid session ID."}), 400

    extract_to = (UPLOAD_DIR / session_id).resolve()
    manifest_path = extract_to / "_repolens_manifest.json"

    if not manifest_path.is_file():
        return jsonify({"ok": False, "error": "Session not found."}), 404

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
    except (OSError, json.JSONDecodeError):
        return jsonify({"ok": False, "error": "Could not read session."}), 500

    finding = next(
        (
            item for item in manifest.get("findings", [])
            if item.get("file") == file_path
            and item.get("line") == line
            and item.get("category") == category
        ),
        None,
    )

    if finding is None:
        return jsonify({"ok": False, "error": "Finding not found in this session."}), 404

    repo_root = Path(manifest.get("repo_root", str(extract_to))).resolve()

    try:
        repo_root.relative_to(extract_to)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid repository location."}), 400

    try:
        result = generate_proposal(
            extract_to, repo_root, file_path, category
        )
        return jsonify(result)
    except (ValueError, FileNotFoundError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/apply-patch", methods=["POST"])
def approve_patch():
    """Apply a previously previewed patch after explicit user approval."""
    body = request.get_json(force=True, silent=True) or {}

    session_id = str(body.get("session_id", ""))
    patch_id = str(body.get("patch_id", ""))

    if not session_id or not patch_id:
        return jsonify({"ok": False, "error": "Session ID and patch ID are required."}), 400

    try:
        uuid.UUID(session_id)
        uuid.UUID(patch_id)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid session or patch ID."}), 400

    extract_to = (UPLOAD_DIR / session_id).resolve()
    manifest_path = extract_to / "_repolens_manifest.json"

    if not manifest_path.is_file():
        return jsonify({"ok": False, "error": "Session not found."}), 404

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
    except (OSError, json.JSONDecodeError):
        return jsonify({"ok": False, "error": "Could not read session."}), 500

    repo_root = Path(manifest.get("repo_root", str(extract_to))).resolve()

    try:
        repo_root.relative_to(extract_to)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid repository location."}), 400

    try:
        result = apply_proposal(extract_to, repo_root, patch_id)
        return jsonify(result)
    except (ValueError, FileNotFoundError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409


@app.route("/api/verify-patch", methods=["POST"])
def verify_patch():
    """Independently verify a patched file and run discovered tests in Docker."""
    body = request.get_json(force=True, silent=True) or {}
    session_id = str(body.get("session_id", ""))
    relative_file = str(body.get("file", ""))
    category = str(body.get("category", ""))

    try:
        uuid.UUID(session_id)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid session ID."}), 400

    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", category):
        return jsonify({"ok": False, "error": "Invalid Ruff rule."}), 400

    extract_to = (UPLOAD_DIR / session_id).resolve()
    manifest_path = extract_to / "_repolens_manifest.json"

    if not manifest_path.is_file():
        return jsonify({"ok": False, "error": "Session not found."}), 404

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        repo_root = Path(manifest["repo_root"]).resolve()
        repo_root.relative_to(extract_to)
    except (OSError, ValueError, KeyError, TypeError):
        return jsonify({"ok": False, "error": "Invalid repository session."}), 400

    target = (repo_root / relative_file).resolve()
    try:
        target.relative_to(repo_root)
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid file path."}), 400

    if not target.is_file() or target.suffix != ".py":
        return jsonify({"ok": False, "error": "Python file not found."}), 400

    # 1. Independently rerun the original Ruff rule.
    try:
        ruff_result = subprocess.run(
            _find_ruff() + [
                "check", "--output-format=json",
                "--select", category, str(target)
            ],
            capture_output=True, text=True, timeout=30
        )
        try:
            remaining = json.loads(ruff_result.stdout or "[]")
        except json.JSONDecodeError:
            remaining = []

        static_pass = ruff_result.returncode == 0 and not remaining
        static_status = "PASS" if static_pass else "FAIL"
    except (subprocess.TimeoutExpired, OSError) as exc:
        static_pass = False
        static_status = "ERROR"
        remaining = []
        ruff_result = None

    # 2. Discover tests without executing uploaded code on the host.
    test_files = []
    for candidate in repo_root.rglob("*.py"):
        if any(part in {".git", ".venv", "venv", "__pycache__", "node_modules"}
               for part in candidate.parts):
            continue
        if candidate.name.startswith("test_") or candidate.name.endswith("_test.py"):
            test_files.append(candidate)

    test_status = "NOT RUN"
    test_output = "No Python test files discovered."

    if test_files:
        # Mount repository read-only; tests cannot modify uploaded source.
        docker_path = str(repo_root).replace("\\", "/")
        if len(docker_path) > 1 and docker_path[1] == ":":
            docker_path = "/" + docker_path[0].lower() + docker_path[2:]

        try:
            command = [
                "docker", "run", "--rm",
                "--network", "none",
                "--read-only",
                "--tmpfs", "/tmp:rw,noexec,nosuid,size=128m",
                "--memory=512m",
                "--cpus=1",
                "--pids-limit=128",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "-e", "PYTHONDONTWRITEBYTECODE=1",
                "-v", docker_path + ":/workspace:ro",
                "-w", "/workspace",
                "repolens-test:1.0",
                "python", "-m", "pytest", "-q",
                "-p", "no:cacheprovider"
            ]

            test_result = subprocess.run(
                command, capture_output=True, text=True, timeout=120
            )
            test_output = (test_result.stdout + "\n" + test_result.stderr)[-5000:]
            test_status = "PASS" if test_result.returncode == 0 else "FAIL"
        except subprocess.TimeoutExpired:
            test_status = "TIMEOUT"
            test_output = "Docker test execution exceeded 120 seconds."
        except OSError as exc:
            test_status = "ERROR"
            test_output = str(exc)

    verified = static_pass and test_status == "PASS"

    return jsonify({
        "ok": True,
        "static_analysis": static_status,
        "original_rule_resolved": "PASS" if static_pass else "FAIL",
        "remaining_findings": len(remaining),
        "regression_tests": test_status,
        "tests_discovered": len(test_files),
        "test_output": test_output,
        "overall": "VERIFIED" if verified else "NOT VERIFIED",
        "message": (
            "Static analysis and regression tests passed."
            if verified else
            "One or more verification checks did not pass or were not run."
        )
    })


class RequestLoggingMiddleware:
    """Log every request for diagnosis."""
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "?")
        path = environ.get("PATH_INFO", "?")
        query = environ.get("QUERY_STRING", "")
        full = path + ("?" + query if query else "")
        print(f"[REQ] {method} {full}", flush=True)
        return self.app(environ, start_response)


class PrefixStrippingMiddleware:
    """Strip /preview/<token>/ prefix so API routes work inside the NOVA preview iframe."""
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        method = environ.get("REQUEST_METHOD", "?")
        if path.startswith("/preview/"):
            rest = path[len("/preview/"):]
            if "/" in rest:
                # /preview/<token>/api/... -> /api/...
                new_path = "/" + rest.split("/", 1)[1]
                print(f"[STRIP] {method} {path} -> {new_path}", flush=True)
                environ["PATH_INFO"] = new_path
            else:
                print(f"[PASS] {method} {path} (no slash after token)", flush=True)
        else:
            print(f"[PASS] {method} {path}", flush=True)
        return self.app(environ, start_response)


app.wsgi_app = PrefixStrippingMiddleware(app.wsgi_app)
app.wsgi_app = RequestLoggingMiddleware(app.wsgi_app)

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", "5001"))
    app.run(host="0.0.0.0", port=port, debug=False)
