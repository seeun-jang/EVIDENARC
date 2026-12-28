"""Inspect release payloads without extracting archives or printing sensitive matches."""
from __future__ import annotations

from email.parser import BytesParser
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tomllib
import zipfile

from release_scan import issues


def check_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("Unsafe distribution member path")
    forbidden = {".git", ".venv", "artifacts", "node_modules", "models", "holdout"}
    if forbidden.intersection(path.parts) or any(p.startswith(".env") for p in path.parts):
        raise ValueError("Private or generated payload present")
    return path


VERSION = tomllib.loads((Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def check_content(name: str, data: bytes):
    if issues(data):
        raise ValueError("Privacy/credential pattern in distribution payload")
    if name.endswith(("/METADATA", "/PKG-INFO")):
        metadata = BytesParser().parsebytes(data)
        assert metadata["Name"] == "evidenarc"
        assert metadata["Version"] == VERSION
        assert metadata["License-Expression"] == "MIT"
        assert "Author-email" not in metadata and "Maintainer-email" not in metadata


def main(directory: Path):
    wheels = list(directory.glob("*.whl"))
    sources = list(directory.glob("*.tar.gz"))
    assert len(wheels) == len(sources) == 1, "Expected exactly one wheel and source distribution"
    with zipfile.ZipFile(wheels[0]) as z:
        names = z.namelist()
        assert any(n.endswith("/METADATA") for n in names)
        assert any(n.endswith("/LICENSE") for n in names)
        assert "evidenarc/engine.py" in names
        assert "evidenarc/registered_tools.py" in names and "evidenarc/registered_http.py" in names
        assert "evidenarc/native_tools.py" in names and "evidenarc/native_agent_demo.py" in names
        assert "evidenarc/framework_tools.py" in names
        assert "evidenarc/langgraph_relay.py" in names and "evidenarc/langgraph_evidence.py" in names
        assert "evidenarc/journal_audit.py" in names
        assert "evidenarc/team.py" in names and "evidenarc/team_lab.py" in names
        for name in names:
            path = check_path(name)
            assert path.parts[0] == "evidenarc" or path.parts[0].endswith(".dist-info")
            if not name.endswith("/"):
                check_content(name, z.read(name))
    with tarfile.open(sources[0], "r:gz") as t:
        names = t.getnames()
        assert any(n.endswith("/PACKAGE.md") for n in names)
        assert any(n.endswith("/PKG-INFO") for n in names)
        assert any(n.endswith("/examples/helpdesk/app.py") for n in names)
        assert any(n.endswith("/examples/helpdesk/run.py") for n in names)
        assert any(n.endswith("/tests/test_team.py") for n in names)
        assert any(n.endswith("/tests/test_journal_audit.py") for n in names)
        for member in t.getmembers():
            check_path(member.name)
            assert member.isfile() or member.isdir(), "Unexpected source archive member type"
            if member.isfile():
                source = t.extractfile(member)
                assert source is not None
                check_content(member.name, source.read())
    print("Verified one MIT wheel and source distribution; no pattern findings.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
