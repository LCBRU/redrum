import os
import re
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from looseversion import LooseVersion
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

if os.name == "nt":
    user_config_dir = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "lbrc" / "redrum"
elif sys.platform == "darwin":
    user_config_dir = Path.home() / "Library" / "Application Support" / "redrum"
else:
    user_config_dir = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "redrum"

user_downloads_dir = Path.home() / "Downloads"
console = Console()

DEFAULT_CONFIG: dict[str, Any] = {
    "download_path": user_downloads_dir,
    "servers": [],
    "ssh_config_path": Path.home() / ".ssh" / "config",
    "ssh_hostname_regex": None,
    "redcap_directory": "/var/www/htdocs",
}


def load_config() -> dict:
    path = user_config_dir / "config.toml"

    if not path.is_file():
        return DEFAULT_CONFIG.copy()

    with path.open("rb") as file:
        return DEFAULT_CONFIG | tomllib.load(file)


config = load_config()


def select_item_from_list(title: str, columns: list[str], items: dict[str, dict[str, str]]) -> str|None:

    if not items:
        return None

    table = Table(title=title)

    table.add_column("Option", justify="right", style="cyan", no_wrap=True)

    for c in columns:
        table.add_column(c.title(), style="magenta")

    for i, (_, f) in enumerate(items.items(), 1):
        print(f)
        cols = [str(i)]

        for c in columns:
            cols.append(f[c])

        table.add_row(*cols)

    console.clear()
    console.print(table)

    result = Prompt.ask(
        "Select an option or 'q' to quit",
        choices=[str(i) for i in range(1, len(items) + 1)] + ["q"],
        default="q",
    )

    if result.isnumeric():
        return list(items.keys())[int(result) - 1]


def select_upgrade_file() -> Path | None:
    download_directory = Path(config["download_path"])

    upgrade_files = sorted(
        [
            f.stem.removeprefix("redcap")
            for f in download_directory.glob("redcap*.zip")
        ],
        key=LooseVersion,
    )

    uf_dict = {
        f: {"file": f}
        for f in upgrade_files
    }

    result = select_item_from_list(
        title="Available Upgrade Files",
        columns=['file'],
        items=uf_dict,
    )

    if result:
        return download_directory / f'redcap{result}.zip'


def get_hostnames_from_ssh_config() -> list[dict[str, str]]:
    ssh_config = Path(config["ssh_config_path"])

    if not ssh_config.is_file():
        return []

    hostnames = []
    with ssh_config.open() as file:
        for line in file:
            fields = line.split("#", 1)[0].split()
            if len(fields) < 2 or fields[0].lower() != "host":
                continue

            hostnames.extend(
                hostname
                for hostname in fields[1:]
                if not any(char in hostname for char in "*!?")
            )

    if config["ssh_hostname_regex"]:
        hostnames = sorted([
            hostname
            for hostname in hostnames
            if re.search(config["ssh_hostname_regex"], hostname)
        ])

    return [{
        "hostname": h,
    } for h in hostnames]


def get_current_redcap_version(server: dict) -> str | None:
    try:
        version_folders: list[str] = subprocess.check_output(
            ['ssh', server["hostname"], f'ls -d {server["redcap_directory"]}/redcap_v*'],
            stderr=subprocess.DEVNULL,
        ).decode().strip().splitlines()

        max_version = max(
            (f.split('/')[-1].removeprefix('redcap_v') for f in version_folders),
            key=LooseVersion,
            default=None,
        )

        return max_version

    except subprocess.CalledProcessError:
        return None
    

def add_current_redcap_version_to_servers(servers: dict[str, dict[str, Any]]) -> None:
    server_list = list(servers.values())
    if not server_list:
        return

    with ThreadPoolExecutor(max_workers=min(8, len(server_list))) as executor:
        versions = executor.map(get_current_redcap_version, server_list)
        for server, version in zip(server_list, versions, strict=True):
            server["current_redcap_version"] = version or '<version_not_found>'
        
def select_server() -> dict | None:
    DEFAULT_SERVER: dict[str, Any] = {
        "redcap_directory": config["redcap_directory"],
    }

    servers = config["servers"]

    if not servers:
        servers = get_hostnames_from_ssh_config()
    
    server_dict = {
        s['hostname']: DEFAULT_SERVER | s
        for s in servers
    }

    add_current_redcap_version_to_servers(server_dict)
    
    selected = select_item_from_list(
        title="Available Servers",
        columns=['hostname', 'redcap_directory', 'current_redcap_version'],
        items=server_dict,
    )

    if selected:
        return server_dict[selected]
    

@contextmanager
def redcap_folder(upgrade_file: Path) -> Generator[Path]:
    with tempfile.TemporaryDirectory() as tmpdirname:
        with zipfile.ZipFile(upgrade_file, 'r') as zip_ref:
            console.print(f'Unzipping file {upgrade_file} ...')
            zip_ref.extractall(tmpdirname)

        redcap_folder = next(Path(tmpdirname).glob('redcap/redcap_v[0-9]*'))

        yield redcap_folder


def upgrade_redcap(redcap_folder: Path, server: dict) -> None:
    console.clear()
    console.print(
        f"Upgrading REDCap on server {server['hostname']} in folder {server['redcap_directory']} ..."
    )

    subprocess.check_output(['scp', '-r', redcap_folder, f'{server["hostname"]}:{server["redcap_directory"]}'])

    console.clear()

    console.print(
        f"[green]Upgrade completed successfully on server {server['hostname']} "
        f"to directory {server['redcap_directory']}.[/green]"
    )
    Prompt.ask(
        "[orange]Package copied.  Complete the upgrade in the REDCap front "
        "end...[/orange]"
    )


def clean_upgrades() -> None:
    download_directory = Path(config["download_path"])

    upgrade_files = list(download_directory.glob("redcap*.zip"))

    if not upgrade_files:
        return

    console.clear()    
    if Prompt.ask(
        f"[red]Do you want to delete {len(upgrade_files)} upgrade files?[/red]",
        choices=["y", "n"],
        default="n",
    ) != "y":
        return

    for file_to_delete in upgrade_files:
        file_to_delete.unlink()


def main() -> None:
    print("Running REDRUM...")

    upgrade_file = select_upgrade_file()

    if upgrade_file:
        with redcap_folder(upgrade_file) as rf:
            while server := select_server():
                upgrade_redcap(rf, server)

    clean_upgrades()

if __name__ == "__main__":
    main()
