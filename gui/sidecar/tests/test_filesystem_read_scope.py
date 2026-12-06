"""filesystem_tool read scoping under the "direct" backend.

The "mcp" backend relied on the npx filesystem server to enforce roots; the
"direct" backend has no such server, so reads must be root-checked in-process
(security-verifier finding, 2026-12-06: direct mode could read /etc/hosts).
"""
import os

import pytest

from core.constitution import ConstitutionViolation
from tools import filesystem_tool as ft


@pytest.fixture
def vault(tmp_path, monkeypatch):
    root = tmp_path / "vault"
    (root / "notes").mkdir(parents=True)
    (root / "notes" / "a.md").write_text("inside")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret")
    monkeypatch.setattr(ft, "_BACKEND", "direct")
    monkeypatch.setattr(ft, "_allowed_roots", lambda: [str(root)])
    return root, outside


def test_reads_and_lists_inside_root(vault):
    root, _ = vault
    assert ft.read_text_file(str(root / "notes" / "a.md")) == "inside"
    assert ft.list_directory(str(root / "notes")) == ["a.md"]
    assert ft.list_directory(str(root)) == ["notes"]


@pytest.mark.parametrize("rel", ["../outside/secret.txt", "notes/../../outside/secret.txt"])
def test_dotdot_escape_denied(vault, rel):
    root, _ = vault
    with pytest.raises(ConstitutionViolation):
        ft.read_text_file(str(root / rel))


def test_absolute_outside_denied(vault):
    _, outside = vault
    with pytest.raises(ConstitutionViolation):
        ft.read_text_file(str(outside / "secret.txt"))
    with pytest.raises(ConstitutionViolation):
        ft.list_directory(str(outside))
    with pytest.raises(ConstitutionViolation):
        ft.read_text_file("/etc/hosts")


def test_symlink_inside_vault_pointing_out_denied(vault):
    root, outside = vault
    os.symlink(outside / "secret.txt", root / "notes" / "link.md")
    os.symlink(outside, root / "linkdir")
    with pytest.raises(ConstitutionViolation):
        ft.read_text_file(str(root / "notes" / "link.md"))
    with pytest.raises(ConstitutionViolation):
        ft.list_directory(str(root / "linkdir"))


def test_sibling_prefix_not_confused_with_root(vault, tmp_path):
    root, _ = vault
    sib = tmp_path / "vault-evil"
    sib.mkdir()
    (sib / "x.md").write_text("x")
    with pytest.raises(ConstitutionViolation):
        ft.read_text_file(str(sib / "x.md"))
