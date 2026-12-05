import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from redrum import cli


def test_load_config_returns_defaults_when_config_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        cli,
        "platform_dirs",
        SimpleNamespace(user_config_dir=str(tmp_path)),
    )

    assert cli.load_config() == cli.DEFAULT_CONFIG


def test_load_config_merges_toml_over_defaults(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    config_dir = tmp_path / "redrum"
    config_dir.mkdir()
    (config_dir / "config.toml").write_text(
        'download_path = "/tmp/redcap"\nservers = ["server-one"]\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        cli,
        "platform_dirs",
        SimpleNamespace(user_config_dir=str(config_dir)),
    )

    assert cli.load_config() == {
        "download_path": "/tmp/redcap",
        "servers": ["server-one"],
    }


def test_select_item_from_empty_list_returns_none() -> None:
    assert cli.select_item_from_list("Servers", []) is None


def test_select_item_from_list_returns_selection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli.console, "clear", lambda: None)
    monkeypatch.setattr(cli.console, "print", lambda _value: None)
    monkeypatch.setattr(cli.Prompt, "ask", lambda *args, **kwargs: "2")

    assert cli.select_item_from_list("Servers", ["one", "two"]) == "two"


def test_select_item_from_list_returns_none_for_quit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli.console, "clear", lambda: None)
    monkeypatch.setattr(cli.console, "print", lambda _value: None)
    monkeypatch.setattr(cli.Prompt, "ask", lambda *args, **kwargs: "q")

    assert cli.select_item_from_list("Servers", ["one"]) is None


def test_select_upgrade_file_orders_versions_and_returns_archive(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    (tmp_path / "redcap14.0.1.zip").touch()
    (tmp_path / "redcap14.0.2.zip").touch()
    (tmp_path / "notes.txt").touch()
    monkeypatch.setattr(cli, "config", {"download_path": str(tmp_path)})
    monkeypatch.setattr(
        cli,
        "select_item_from_list",
        lambda title, items: items[-1],
    )

    result = cli.select_upgrade_file()

    assert result == tmp_path / "redcap14.0.2.zip"


def test_select_server_uses_configured_servers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "config", {"servers": ["server-one", "server-two"]})
    monkeypatch.setattr(
        cli,
        "select_item_from_list",
        lambda title, items: items[0],
    )

    assert cli.select_server() == "server-one"


def test_add_current_redcap_version_to_servers_checks_servers_concurrently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    barrier = threading.Barrier(2)

    def get_version(server: dict[str, str]) -> str | None:
        barrier.wait(timeout=2)
        return "14.0.1" if server["hostname"] == "server-one" else None

    servers = {
        "server-one": {"hostname": "server-one"},
        "server-two": {"hostname": "server-two"},
    }
    monkeypatch.setattr(cli, "get_current_redcap_version", get_version)

    cli.add_current_redcap_version_to_servers(servers)

    assert servers == {
        "server-one": {
            "hostname": "server-one",
            "current_redcap_version": "14.0.1",
        },
        "server-two": {
            "hostname": "server-two",
            "current_redcap_version": "<version_not_found>",
        },
    }


def test_redcap_folder_extracts_release_directory(tmp_path: Path) -> None:
    archive = tmp_path / "redcap14.0.2.zip"
    release_file = "redcap/redcap_v14.0.2/index.php"

    with zipfile.ZipFile(archive, "w") as zip_file:
        zip_file.writestr(release_file, "<?php")

    with cli.redcap_folder(archive) as release_folder:
        assert release_folder.name == "redcap_v14.0.2"
        assert (release_folder / "index.php").read_text(encoding="utf-8") == "<?php"


def test_upgrade_redcap_runs_scp_and_waits_for_confirmation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[list[str]] = []
    prompts: list[str] = []

    monkeypatch.setattr(
        cli.console,
        "print",
        lambda _value: None,
    )
    monkeypatch.setattr(
        cli.subprocess,
        "check_output",
        lambda command: calls.append(command) or b"",
    )
    monkeypatch.setattr(
        cli.Prompt,
        "ask",
        lambda message: prompts.append(message) or "",
    )
    release_folder = tmp_path / "redcap_v14.0.2"

    cli.upgrade_redcap(release_folder, "server-one")

    assert calls == [
        [
            "scp",
            "-r",
            release_folder,
            "server-one:/local/www/htdocs",
        ]
    ]
    assert len(prompts) == 1
