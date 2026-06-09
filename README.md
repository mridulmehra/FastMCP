# FastMCP Project Prerequisites Server

Very basic HTTP MCP server.

Give one public project URL, and it returns:
- what stack/tools are used
- basic prerequisites
- key dependencies found from common manifest files

## What this uses
- Python
- FastMCP (`fastmcp`)
- HTTP transport (not stdio)
- `git` on the host machine for cloning repos

## Install
```bash
pip install -r requirements.txt
```

## Run (HTTP MCP)
```bash
python main.py
```

The server also reads env vars by default:
- `HOST` (default: `0.0.0.0`)
- `PORT` (default: `8000`)
- `MCP_PATH` (default: `/mcp`)

Render/Railway start command example:
```bash
python main.py --host 0.0.0.0 --port $PORT --path /mcp
```

## Available MCP tools
- `generate_prerequisites_doc(project_url: str)`
- `supported_inputs()`

## Example input URL
- `https://github.com/owner/repo`

## Notes
- Only public repos are supported.
- The server does shallow clone (`--depth 1`) for speed.

