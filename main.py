import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastmcp import FastMCP

from project_analyzer import analyze_local_project


mcp = FastMCP(
    "project-prereq-docs",
    instructions=(
        "Give a public project URL to get simple prerequisite documentation, "
        "key tech stack details, and what is used in the project."
    ),
)


def _clone_repository(project_url: str, destination: Path) -> Path:
    if shutil.which("git") is None:
        raise RuntimeError("git is not installed on this server.")

    cmd = ["git", "clone", "--depth", "1", project_url, str(destination)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        stderr = result.stderr.strip() or "Unknown git error"
        raise RuntimeError(f"Could not clone repository: {stderr}")
    return destination


@mcp.tool
def generate_prerequisites_doc(project_url: str) -> str:
    """Generate simple prerequisite docs from a public project URL."""
    with tempfile.TemporaryDirectory(prefix="mcp_repo_") as temp_dir:
        repo_path = Path(temp_dir) / "repo"
        _clone_repository(project_url=project_url, destination=repo_path)
        return analyze_local_project(repo_path)


@mcp.tool
def supported_inputs() -> str:
    """Show accepted project URL formats."""
    return (
        "Use a public git URL, for example:\n"
        "- https://github.com/owner/repo\n"
        "- https://gitlab.com/group/repo\n"
        "- https://bitbucket.org/workspace/repo"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="FastMCP HTTP server")
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    parser.add_argument("--path", default=os.getenv("MCP_PATH", "/mcp"))
    args = parser.parse_args()

    mcp.run(transport="http", host=args.host, port=args.port, path=args.path)
