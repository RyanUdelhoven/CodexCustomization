"""Locate the private research checkout and the separate local evidence library."""
import argparse
import json
import os
from pathlib import Path


MARKER = {"kind": "private-interview-research", "schema_version": 1}
MARKER_FILE = "research.json"


def settings():
    path = Path(os.environ.get("INTERVIEW_RESEARCH_CONFIG",
                               Path.home() / ".config/interview-research/settings.json"))
    if not path.exists():
        if "INTERVIEW_RESEARCH_CONFIG" in os.environ:
            raise ValueError("The selected research settings file is missing")
        return {}
    config = json.loads(path.read_text())
    if not isinstance(config, dict):
        raise ValueError("Research settings must be a JSON object")
    return config


def configured_root():
    location = os.environ.get("INTERVIEW_RESEARCH_HOME") or settings().get("root")
    return workspace(location) if location else None


def _overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def workspace(root=None):
    location = root or os.environ.get("INTERVIEW_RESEARCH_HOME") or settings().get("root")
    if not location:
        raise ValueError("Configure the private research checkout or pass --root")
    root = Path(location).expanduser()
    if not root.is_absolute():
        raise ValueError("Use an absolute private research path")
    root = root.resolve(strict=True)
    # Keep even a copied marker from authorizing writes into these other stores.
    for path in (Path(__file__).resolve().parents[3], Path.home() / ".codex",
                 Path.home() / "Documents/Notes", evidence_root()):
        if _overlap(root, path.resolve()):
            raise ValueError("Research checkout must be separate from customization, vault and evidence")
    marker = root / MARKER_FILE
    if marker.is_symlink() or not marker.is_file() or json.loads(marker.read_text()) != MARKER:
        raise ValueError("The selected folder needs the private research marker (research.json)")
    return root


def evidence_root():
    path = Path(os.environ.get("YOUTUBE_RESEARCH_HOME") or settings().get("library")
                or Path.home() / "Documents/ChatGPT/YouTube Research").expanduser()
    if not path.is_absolute():
        raise ValueError("Use an absolute local evidence-library path")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("location", choices=("root", "library", "summary_project",
                                              "legacy_summaries", "timezone", "channel_aliases"))
    key = parser.parse_args().location
    if key == "root":
        result = workspace()
    elif key == "library":
        result = evidence_root()
    elif key == "channel_aliases":
        result = json.dumps(settings().get(key, {}), ensure_ascii=False)
    else:
        result = settings().get(key)
        if not result:
            parser.error(f"Configure {key} or obtain a specific destination from the user")
    print(result)


if __name__ == "__main__":
    main()
