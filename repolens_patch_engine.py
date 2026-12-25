from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import uuid
import shutil
import sys


def _find_ruff():
    found = shutil.which('ruff')
    if found:
        return [found]
    alt = Path.home() / '.local' / 'bin' / 'ruff'
    if alt.exists():
        return [str(alt)]
    return [sys.executable, '-m', 'ruff']


def _safe_target(session_dir, repo_root, relative_path):
    session_dir = Path(session_dir).resolve()
    repo_root = Path(repo_root).resolve()

    try:
        repo_root.relative_to(session_dir)
    except ValueError:
        raise ValueError("Invalid repository location.")

    target = (repo_root / relative_path).resolve()

    try:
        target.relative_to(repo_root)
    except ValueError:
        raise ValueError("File path escapes the repository.")

    if target.suffix != ".py" or not target.is_file():
        raise ValueError("Only existing Python files can be patched.")

    return target


def generate_proposal(session_dir, repo_root, relative_path, category):
    """Generate a non-destructive Ruff patch proposal."""

    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,15}", category):
        raise ValueError("Invalid Ruff rule.")

    target = _safe_target(session_dir, repo_root, relative_path)
    original = target.read_bytes()
    original_hash = hashlib.sha256(original).hexdigest()

    command = _find_ruff() + [
        "check",
        "--diff",
        "--select", category,
        "--no-unsafe-fixes",
        str(target),
    ]

    try:
        result = subprocess.run(
            command,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Patch generation timed out.")

    if result.returncode not in (0, 1):
        raise RuntimeError(
            result.stderr.strip() or "Ruff could not generate a patch."
        )

    diff = result.stdout.strip()

    if not diff or "Would fix" not in diff:
        return {
            "ok": True,
            "available": False,
            "message": "No safe automatic fix is available for this finding.",
        }

    # Confirm that --diff did not modify the uploaded file.
    current_hash = hashlib.sha256(target.read_bytes()).hexdigest()

    if current_hash != original_hash:
        raise RuntimeError("Source file unexpectedly changed during preview.")

    patch_id = str(uuid.uuid4())
    proposal_dir = Path(session_dir) / "_repolens_patches"
    proposal_dir.mkdir(parents=True, exist_ok=True)

    proposal = {
        "patch_id": patch_id,
        "file": relative_path,
        "category": category,
        "original_sha256": original_hash,
        "diff": diff,
    }

    proposal_path = proposal_dir / (patch_id + ".json")
    proposal_path.write_text(
        json.dumps(proposal, indent=2),
        encoding="utf-8",
    )

    return {
        "ok": True,
        "available": True,
        "patch_id": patch_id,
        "file": relative_path,
        "rule": category,
        "diff": diff,
        "requires_approval": True,
    }


def apply_proposal(session_dir, repo_root, patch_id):
    """Apply a previously generated proposal after explicit approval."""

    try:
        uuid.UUID(patch_id)
    except ValueError:
        raise ValueError("Invalid patch ID.")

    session_dir = Path(session_dir).resolve()
    proposal_path = (
        session_dir / "_repolens_patches" / (patch_id + ".json")
    ).resolve()

    try:
        proposal_path.relative_to(session_dir)
    except ValueError:
        raise ValueError("Invalid patch location.")

    if not proposal_path.is_file():
        raise FileNotFoundError("Patch proposal not found.")

    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))

    target = _safe_target(
        session_dir,
        repo_root,
        proposal["file"],
    )

    original = target.read_bytes()
    current_hash = hashlib.sha256(original).hexdigest()

    if current_hash != proposal["original_sha256"]:
        raise RuntimeError(
            "Source file changed after preview. Generate a new patch."
        )

    backup_dir = session_dir / "_repolens_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    backup_path = backup_dir / (patch_id + ".bak")
    backup_path.write_bytes(original)

    command = _find_ruff() + [
        "check",
        "--fix",
        "--select", proposal["category"],
        "--no-unsafe-fixes",
        str(target),
    ]

    try:
        result = subprocess.run(
            command,
            cwd=str(Path(repo_root).resolve()),
            capture_output=True,
            text=True,
            timeout=30,
        )

        updated = target.read_bytes()

        if result.returncode not in (0, 1) or updated == original:
            target.write_bytes(original)
            raise RuntimeError(
                result.stderr.strip()
                or "The proposed fix could not be applied."
            )

        return {
            "ok": True,
            "applied": True,
            "patch_id": patch_id,
            "file": proposal["file"],
            "message": "Approved patch applied successfully.",
            "backup_available": True,
        }

    except Exception:
        if target.exists():
            target.write_bytes(original)
        raise
