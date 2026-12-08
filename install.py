#!/usr/bin/env python3
"""Zero-dependency installer for the travel-price-compare AI Agent Skill.

Supports Antigravity (global plugin), Claude Code, Codex, and generic Agent Skills
(~/.agents/skills). Designed so any AI agent can install, personalise, and verify
the skill in one command on macOS, Linux, or Windows.

Examples:
  python3 install.py
  python3 install.py --target antigravity
  python3 install.py --target auto --home-city "London, UK" --home-airports "LHR, LGW, STN" --currency GBP
  python3 install.py --target all --json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_NAME = "travel-price-compare"
REPO_ROOT = Path(__file__).resolve().parent

SKILL_FILES = [
    "SKILL.md",
    "preferences.md",
    "README.md",
    "README.zh-CN.md",
    "references",
    "scripts",
    "mcp",
    "examples",
    "tests",
]

ANTIGRAVITY_PLUGIN_JSON = {
    "name": SKILL_NAME,
    "displayName": "Travel Price Compare",
    "version": "1.0.0",
    "description": (
        "Search-only travel price comparison across flights, trains, buses, ferries, "
        "hotels, and Airbnb with true all-in ranking."
    ),
    "suggestedPrompts": [
        "Compare flights and stays from London to Barcelona for 2 adults for 4 nights",
        "Compare train vs flight from Edinburgh to London next Friday",
        "Find the best-value hotels and Airbnbs in Tokyo for 5 nights",
    ],
}


def _prefs_needs_setup(text: str) -> bool:
    for key in ("Home city", "Currency"):
        m = re.search(rf"^\|\s*{re.escape(key)}\s*\|\s*([^|]*)\|", text, flags=re.MULTILINE)
        if m and "[Not set yet" in m.group(1):
            return True
    return False


def _copy_skill_tree(src_root: Path, dst_dir: Path, overwrite_preferences: bool = False) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    preserved_prefs: str | None = None
    existing_prefs = dst_dir / "preferences.md"
    if existing_prefs.exists() and not overwrite_preferences:
        text = existing_prefs.read_text(encoding="utf-8")
        if not _prefs_needs_setup(text):
            preserved_prefs = text

    for item in SKILL_FILES:
        src = src_root / item
        if not src.exists():
            continue
        dst = dst_dir / item
        if src.is_dir():
            if dst.exists() or dst.is_symlink():
                shutil.rmtree(dst) if not dst.is_symlink() else dst.unlink()
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
        else:
            if dst.is_symlink():
                dst.unlink()
            shutil.copy2(src, dst)

    if preserved_prefs is not None:
        existing_prefs.write_text(preserved_prefs, encoding="utf-8")
    return dst_dir


def _link_or_copy(canonical_dir: Path, target_dir: Path, overwrite_preferences: bool = False) -> tuple[Path, str]:
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    if target_dir.resolve() == canonical_dir.resolve():
        return target_dir, "canonical"

    # Preserve existing customised preferences if target was previously a real directory
    if target_dir.exists() and not target_dir.is_symlink():
        existing_prefs = target_dir / "preferences.md"
        canonical_prefs = canonical_dir / "preferences.md"
        if existing_prefs.exists() and not overwrite_preferences:
            txt = existing_prefs.read_text(encoding="utf-8")
            if not _prefs_needs_setup(txt) and _prefs_needs_setup(canonical_prefs.read_text(encoding="utf-8")):
                canonical_prefs.write_text(txt, encoding="utf-8")
        shutil.rmtree(target_dir)
    elif target_dir.is_symlink():
        target_dir.unlink()

    try:
        os.symlink(canonical_dir, target_dir, target_is_directory=True)
        return target_dir, "symlink"
    except OSError:
        _copy_skill_tree(canonical_dir, target_dir, overwrite_preferences=overwrite_preferences)
        return target_dir, "copy"


def update_preferences(prefs_path: Path, home_city: str | None = None,
                       home_airports: str | None = None, currency: str | None = None,
                       home_station: str | None = None) -> bool:
    if not any((home_city, home_airports, currency, home_station)):
        return False
    text = prefs_path.read_text(encoding="utf-8")
    replacements = {
        "Home city": home_city,
        "Home airports (in order)": home_airports,
        "Home rail station": home_station,
        "Currency": currency.upper() if currency else None,
    }
    for key, val in replacements.items():
        if val:
            pattern = rf"^(\|\s*{re.escape(key)}\s*\|)\s*[^|]*\|"
            text = re.sub(pattern, rf"\1 {val.strip()} |", text, flags=re.MULTILINE)
    prefs_path.write_text(text, encoding="utf-8")
    return True


def detect_targets(home: Path) -> list[str]:
    targets: list[str] = ["agents"]
    if (home / ".gemini").exists():
        targets.append("antigravity")
    if (home / ".claude").exists():
        targets.append("claude")
    if (home / ".codex").exists():
        targets.append("codex")
    return targets


def install(target: str = "auto", home: Path | None = None,
            home_city: str | None = None, home_airports: str | None = None,
            currency: str | None = None, home_station: str | None = None,
            overwrite_preferences: bool = False, run_tests: bool = True) -> dict:
    home = home or Path.home()
    if target == "auto":
        targets = detect_targets(home)
    elif target == "all":
        targets = ["agents", "antigravity", "claude", "codex"]
    else:
        targets = [target]

    canonical_dir = home / ".agents" / "skills" / SKILL_NAME
    _copy_skill_tree(REPO_ROOT, canonical_dir, overwrite_preferences=overwrite_preferences)
    prefs_updated = update_preferences(
        canonical_dir / "preferences.md",
        home_city=home_city,
        home_airports=home_airports,
        currency=currency,
        home_station=home_station,
    )

    installed: list[dict] = []
    if "agents" in targets:
        installed.append({"platform": "agents", "path": str(canonical_dir), "mode": "canonical"})

    if "antigravity" in targets:
        plugin_root = home / ".gemini" / "config" / "plugins" / SKILL_NAME
        plugin_root.mkdir(parents=True, exist_ok=True)
        (plugin_root / "plugin.json").write_text(
            json.dumps(ANTIGRAVITY_PLUGIN_JSON, indent=2) + "\n", encoding="utf-8"
        )
        skill_path, mode = _link_or_copy(
            canonical_dir, plugin_root / "skills" / SKILL_NAME, overwrite_preferences=overwrite_preferences
        )
        installed.append({
            "platform": "antigravity",
            "plugin_root": str(plugin_root),
            "path": str(skill_path),
            "mode": mode,
        })

    if "claude" in targets:
        skill_path, mode = _link_or_copy(
            canonical_dir, home / ".claude" / "skills" / SKILL_NAME, overwrite_preferences=overwrite_preferences
        )
        installed.append({"platform": "claude", "path": str(skill_path), "mode": mode})

    if "codex" in targets:
        skill_path, mode = _link_or_copy(
            canonical_dir, home / ".codex" / "skills" / SKILL_NAME, overwrite_preferences=overwrite_preferences
        )
        installed.append({"platform": "codex", "path": str(skill_path), "mode": mode})

    tests_ok: bool | None = None
    test_output = ""
    if run_tests and (canonical_dir / "tests").exists():
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(canonical_dir / "tests")],
            capture_output=True, text=True, check=False,
        )
        tests_ok = proc.returncode == 0
        test_output = (proc.stderr or proc.stdout).strip()

    prefs_needs_setup = _prefs_needs_setup((canonical_dir / "preferences.md").read_text(encoding="utf-8"))
    return {
        "skill": SKILL_NAME,
        "canonical_path": str(canonical_dir),
        "installed": installed,
        "preferences_path": str(canonical_dir / "preferences.md"),
        "preferences_updated": prefs_updated,
        "preferences_needs_setup": prefs_needs_setup,
        "tests_passed": tests_ok,
        "test_summary": test_output.splitlines()[-1] if test_output else "",
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument(
        "--target",
        choices=["auto", "antigravity", "claude", "codex", "agents", "all"],
        default="auto",
        help="which AI agent environment to install for (default: auto-detect installed agents)",
    )
    p.add_argument("--home-city", help="optional: set traveller home city in preferences.md")
    p.add_argument("--home-airports", help="optional: set home airport IATA codes, e.g. 'LHR, LGW'")
    p.add_argument("--home-station", help="optional: set home rail station")
    p.add_argument("--currency", help="optional: set preferred 3-letter currency code, e.g. USD, GBP, CNY")
    p.add_argument("--overwrite-preferences", action="store_true", help="reset existing preferences.md")
    p.add_argument("--skip-tests", action="store_true", help="skip post-install self-test")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON summary")
    a = p.parse_args(argv)

    result = install(
        target=a.target,
        home_city=a.home_city,
        home_airports=a.home_airports,
        currency=a.currency,
        home_station=a.home_station,
        overwrite_preferences=a.overwrite_preferences,
        run_tests=not a.skip_tests,
    )

    if a.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Installed '{SKILL_NAME}' successfully.")
        for entry in result["installed"]:
            print(f"  - {entry['platform']}: {entry['path']} ({entry['mode']})")
        print(f"Preferences file: {result['preferences_path']}")
        if result["tests_passed"] is True:
            print(f"Self-test: PASSED ({result['test_summary']})")
        elif result["tests_passed"] is False:
            print(f"Self-test: FAILED ({result['test_summary']})", file=sys.stderr)
        if result["preferences_needs_setup"]:
            print(
                "\nNext step: Ask the user for their home city/airports and preferred currency, "
                "then re-run with --home-city, --home-airports, --currency (or edit preferences.md)."
            )
    return 0 if result["tests_passed"] is not False else 1


if __name__ == "__main__":
    sys.exit(main())
