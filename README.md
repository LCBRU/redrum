# REDRum - REDCap Release Update Manager

REDRum is a small command-line tool for installing REDCap upgrades on one or
more servers. It detects downloaded REDCap upgrade archives, lets you select
an upgrade and server interactively, extracts the release package, and copies
it to the server with `scp`.

## Requirements

- Python 3.14 or newer, managed with uv
- uv
- An SSH client and `scp`
- SSH access to each REDCap server
- A downloaded REDCap release archive in the configured download directory

The REDCap archive must be named `redcap*.zip`. REDRum also expects the archive
to contain a directory matching `redcap/redcap_v[0-9]*`.

## Installation

Install REDRum as an isolated uv tool directly from GitHub:

```bash
uv tool install git+https://github.com/LCBRU/redrum.git
```

This creates an isolated environment and installs the `redrum` command on your
`PATH`. To upgrade an existing uv tool installation:

```bash
uv tool upgrade redrum
```

To install REDRum from a local checkout instead:

```bash
git clone https://github.com/LCBRU/redrum.git
cd redrum
uv tool install --editable .
```

For development, install the project and development tools with
[uv](https://docs.astral.sh/uv/):

```bash
uv python install 3.14
uv sync
```

The development environment includes pytest, Ruff, and ty.

## Configuration

REDRum reads configuration from `config.toml` in the platform-specific user
configuration directory reported by `platformdirs`.

For example, on Linux this is typically:

```text
~/.config/redrum/config.toml
```

The supported settings are:

```toml
download_path = "/path/to/downloaded/redcap/archives"
servers = [
  "username@redcap-server.example.org",
]
```

- `download_path` specifies where REDRum looks for `redcap*.zip` files. The
  default is the user's platform-specific downloads directory.
- `servers` is the list of SSH targets shown by the server selection prompt.

For an entry in `servers`, use a destination accepted by `scp`, including the
SSH username when needed. `redrum` does not define server host keys or SSH
authentication settings; these should be configured for your environment.

## Usage

Run:

```bash
redrum
```

REDRum will:

1. Scan the download directory for `redcap*.zip` files.
2. Present the available release archives and prompt you to select one.
3. Extract the selected archive and identify the REDCap release directory.
4. Present the configured servers and prompt you to select one.
5. Copy the release directory to `/local/www/htdocs` on the selected server.
6. Prompt you to complete the upgrade from the REDCap front end.

After selecting a server, REDRum continues to offer the server list until you
choose `q` to quit.

> [!IMPORTANT]
> REDRum copies files as the authenticated SSH user and assumes REDCap is
> deployed beneath `/local/www/htdocs`. Before upgrading a server, verify SSH
> access, the destination permissions, and a current backup of the REDCap
> installation and database.

## Development

Run the test suite:

```bash
uv run pytest
```

Run the configured linters and type checker:

```bash
uv run ruff check .
uv run ty check
```

Run the CLI directly from the source tree:

```bash
uv run python -m redrum.cli
```

## License

Licensed under the MIT License. See [LICENSE](LICENSE).

