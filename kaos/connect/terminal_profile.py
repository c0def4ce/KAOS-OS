"""Manage the KAOS profile in Windows Terminal settings (Phase 4 PoC).

The KAOS profile and colour scheme are identified by fixed values so cleanup
never has to guess from display names. Windows Terminal allows JSON comments,
so input is parsed with comments and trailing commas tolerated; files written
back are normalised JSON without comments.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KAOS_PROFILE_NAME = "KAOS"
KAOS_PROFILE_GUID = "{1f8b6c9e-7a2d-4f31-9c5b-0d6e8a4b2f10}"
KAOS_SCHEME_NAME = "KAOS"


class TerminalProfileError(Exception):
    """Windows Terminal settings could not be read or updated."""


def strip_comments(text: str) -> str:
    """Remove JSON comments and trailing commas outside string literals."""
    output: list[str] = []
    index = 0
    length = len(text)
    in_string = False
    escaped = False
    while index < length:
        char = text[index]
        if in_string:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            output.append(char)
            index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            index += 2
            while index < length and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            index += 2
            while index + 1 < length and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        if char in "}]":
            position = len(output) - 1
            while position >= 0 and output[position].isspace():
                position -= 1
            if position >= 0 and output[position] == ",":
                del output[position:]
        output.append(char)
        index += 1
    return "".join(output)


def load_settings(path: Path | str, create: bool = False) -> dict[str, Any]:
    source = Path(path)
    if not source.is_file():
        if create:
            return {"profiles": {"list": []}, "schemes": []}
        raise TerminalProfileError(f"Windows Terminal settings not found: {source}")
    try:
        data = json.loads(strip_comments(source.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise TerminalProfileError(f"cannot parse {source}: {error}") from error
    if not isinstance(data, dict):
        raise TerminalProfileError(f"{source}: settings must be a JSON object")
    return data


def save_settings(path: Path | str, data: dict[str, Any]) -> None:
    source = Path(path)
    try:
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")
    except OSError as error:
        raise TerminalProfileError(f"cannot write {source}: {error}") from error


def profile_list(data: dict[str, Any], create: bool = False) -> list[Any]:
    profiles = data.get("profiles")
    if isinstance(profiles, list):
        return profiles
    if isinstance(profiles, dict):
        entries = profiles.get("list")
        if isinstance(entries, list):
            return entries
        if create:
            profiles["list"] = []
            return profiles["list"]
    if create:
        data["profiles"] = {"list": []}
        return data["profiles"]["list"]
    raise TerminalProfileError("Windows Terminal settings have no profiles list")


def scheme_list(data: dict[str, Any], create: bool = False) -> list[Any]:
    schemes = data.get("schemes")
    if isinstance(schemes, list):
        return schemes
    if create:
        data["schemes"] = []
        return data["schemes"]
    raise TerminalProfileError("Windows Terminal settings have no schemes list")


def is_kaos_profile(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    return entry.get("guid") == KAOS_PROFILE_GUID or entry.get("name") == KAOS_PROFILE_NAME


def add_profile(data: dict[str, Any]) -> dict[str, Any]:
    profiles = profile_list(data, create=True)
    schemes = scheme_list(data, create=True)
    added_profile = not any(is_kaos_profile(entry) for entry in profiles)
    if added_profile:
        profiles.append(
            {
                "guid": KAOS_PROFILE_GUID,
                "name": KAOS_PROFILE_NAME,
                "colorScheme": KAOS_SCHEME_NAME,
            }
        )
    added_scheme = not any(
        isinstance(entry, dict) and entry.get("name") == KAOS_SCHEME_NAME for entry in schemes
    )
    if added_scheme:
        schemes.append(
            {
                "name": KAOS_SCHEME_NAME,
                "background": "#0B1220",
                "foreground": "#E6EDF3",
                "cursorColor": "#F5A524",
            }
        )
    return {"profile_added": added_profile, "scheme_added": added_scheme}


def remove_profile(data: dict[str, Any]) -> dict[str, Any]:
    profiles = profile_list(data, create=True)
    schemes = scheme_list(data, create=True)
    remaining = [entry for entry in profiles if not is_kaos_profile(entry)]
    removed_profiles = len(profiles) - len(remaining)
    data_profiles = data.get("profiles")
    if isinstance(data_profiles, list):
        data["profiles"] = remaining
    else:
        data_profiles["list"] = remaining
    remaining_schemes = [
        entry
        for entry in schemes
        if not (isinstance(entry, dict) and entry.get("name") == KAOS_SCHEME_NAME)
    ]
    removed_schemes = len(schemes) - len(remaining_schemes)
    data["schemes"] = remaining_schemes
    return {"profiles_removed": removed_profiles, "schemes_removed": removed_schemes}


def probe(path: Path | str) -> dict[str, Any]:
    source = Path(path)
    if not source.is_file():
        return {"path": str(source), "exists": False, "profile_present": False, "scheme_present": False}
    data = load_settings(source)
    profiles = data.get("profiles")
    entries = profiles if isinstance(profiles, list) else (profiles or {}).get("list", [])
    schemes = data.get("schemes", [])
    return {
        "path": str(source),
        "exists": True,
        "profile_present": any(is_kaos_profile(entry) for entry in entries if isinstance(entries, list)),
        "scheme_present": any(
            isinstance(entry, dict) and entry.get("name") == KAOS_SCHEME_NAME for entry in schemes
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage the KAOS Windows Terminal profile")
    parser.add_argument("--settings", required=True, help="path to Windows Terminal settings.json")
    parser.add_argument("action", choices=("probe", "add", "remove"))
    args = parser.parse_args(argv)
    try:
        if args.action == "probe":
            print(json.dumps(probe(args.settings), indent=2))
            return 0
        create = args.action == "add"
        data = load_settings(args.settings, create=create)
        result = add_profile(data) if create else remove_profile(data)
        save_settings(args.settings, data)
        print(json.dumps(result, indent=2))
        return 0
    except TerminalProfileError as error:
        print(f"terminal-profile: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
