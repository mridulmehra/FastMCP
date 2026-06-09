import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None


EXTENSION_TO_STACK = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".java": "Java",
    ".kt": "Kotlin",
    ".go": "Go",
    ".rs": "Rust",
    ".cs": "C#",
    ".php": "PHP",
    ".rb": "Ruby",
    ".swift": "Swift",
}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="latin-1", errors="ignore")


def _parse_requirements_txt(path: Path) -> list[str]:
    deps = []
    for line in _read_text(path).splitlines():
        clean = line.strip()
        if not clean or clean.startswith("#") or clean.startswith("-"):
            continue
        deps.append(clean)
    return deps


def _parse_package_json(path: Path) -> list[str]:
    try:
        data = json.loads(_read_text(path))
    except json.JSONDecodeError:
        return []

    deps = []
    for section in ("dependencies", "devDependencies"):
        section_data = data.get(section, {})
        for name, version in section_data.items():
            deps.append(f"{name}@{version}")
    return deps


def _parse_pyproject(path: Path) -> list[str]:
    if tomllib is None:
        return []

    try:
        data = tomllib.loads(_read_text(path))
    except Exception:
        return []

    deps = []
    project_deps = data.get("project", {}).get("dependencies", [])
    deps.extend(project_deps)

    poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    for name, version in poetry_deps.items():
        if name.lower() == "python":
            continue
        if isinstance(version, str):
            deps.append(f"{name}{version}")
        else:
            deps.append(name)

    return deps


def _parse_pom_xml(path: Path) -> list[str]:
    try:
        root = ET.fromstring(_read_text(path))
    except ET.ParseError:
        return []

    deps = []
    for dep in root.findall(".//{*}dependency"):
        group = dep.findtext("{*}groupId", "").strip()
        artifact = dep.findtext("{*}artifactId", "").strip()
        version = dep.findtext("{*}version", "").strip()
        if group and artifact:
            dep_name = f"{group}:{artifact}"
            if version:
                dep_name = f"{dep_name}:{version}"
            deps.append(dep_name)
    return deps


def _parse_go_mod(path: Path) -> list[str]:
    deps = []
    for line in _read_text(path).splitlines():
        clean = line.strip()
        if not clean or clean.startswith("module") or clean.startswith("go "):
            continue
        if clean.startswith("require (") or clean == ")":
            continue
        if clean.startswith("require "):
            clean = clean.replace("require ", "", 1)
        parts = clean.split()
        if len(parts) >= 2:
            deps.append(f"{parts[0]} {parts[1]}")
    return deps


def _parse_cargo_toml(path: Path) -> list[str]:
    if tomllib is None:
        return []
    try:
        data = tomllib.loads(_read_text(path))
    except Exception:
        return []

    deps = []
    for name, version in data.get("dependencies", {}).items():
        if isinstance(version, str):
            deps.append(f"{name}={version}")
        else:
            deps.append(name)
    return deps


def _parse_build_gradle(path: Path) -> list[str]:
    deps = []
    pattern = re.compile(r"(implementation|api|testImplementation)\s+['\"]([^'\"]+)['\"]")
    for line in _read_text(path).splitlines():
        match = pattern.search(line)
        if match:
            deps.append(match.group(2))
    return deps


def _extract_dependencies(repo_path: Path) -> dict[str, list[str]]:
    parsers = {
        "requirements.txt": _parse_requirements_txt,
        "pyproject.toml": _parse_pyproject,
        "package.json": _parse_package_json,
        "pom.xml": _parse_pom_xml,
        "go.mod": _parse_go_mod,
        "Cargo.toml": _parse_cargo_toml,
        "build.gradle": _parse_build_gradle,
        "build.gradle.kts": _parse_build_gradle,
    }

    found = {}
    for file_name, parser in parsers.items():
        for manifest in repo_path.rglob(file_name):
            try:
                rel = str(manifest.relative_to(repo_path))
            except ValueError:
                rel = str(manifest)
            deps = parser(manifest)
            if deps:
                found[rel] = deps
    return found


def _detect_stack(repo_path: Path) -> list[str]:
    stack = set()
    for file_path in repo_path.rglob("*"):
        if not file_path.is_file():
            continue
        tech = EXTENSION_TO_STACK.get(file_path.suffix.lower())
        if tech:
            stack.add(tech)

    if (repo_path / "Dockerfile").exists():
        stack.add("Docker")
    if (repo_path / "docker-compose.yml").exists() or (repo_path / "docker-compose.yaml").exists():
        stack.add("Docker Compose")

    return sorted(stack)


def _detect_prerequisites(stack: list[str], dependencies: dict[str, list[str]], repo_path: Path) -> list[str]:
    reqs = {"Git"}

    manifests = "\n".join(dependencies.keys())
    if "Python" in stack or "requirements.txt" in manifests or "pyproject.toml" in manifests:
        reqs.add("Python 3.10+")
        reqs.add("pip")

    if "JavaScript" in stack or "TypeScript" in stack or "package.json" in manifests:
        reqs.add("Node.js 18+")
        reqs.add("npm or pnpm")

    if "Java" in stack or "pom.xml" in manifests or "build.gradle" in manifests:
        reqs.add("JDK 17+")
        reqs.add("Maven or Gradle")

    if "Go" in stack or "go.mod" in manifests:
        reqs.add("Go")

    if "Rust" in stack or "Cargo.toml" in manifests:
        reqs.add("Rust (cargo)")

    if (repo_path / "Dockerfile").exists() or "Docker" in stack:
        reqs.add("Docker (optional)")

    return sorted(reqs)


def _top_dependencies(dependencies: dict[str, list[str]], max_per_manifest: int = 8) -> list[str]:
    lines = []
    for manifest, deps in sorted(dependencies.items()):
        preview = ", ".join(deps[:max_per_manifest])
        extra = "" if len(deps) <= max_per_manifest else f", ... (+{len(deps) - max_per_manifest} more)"
        lines.append(f"- {manifest}: {preview}{extra}")
    return lines


def analyze_local_project(repo_path: Path) -> str:
    project_name = repo_path.name
    stack = _detect_stack(repo_path)
    dependencies = _extract_dependencies(repo_path)
    prerequisites = _detect_prerequisites(stack, dependencies, repo_path)

    lines = [
        f"# Project Prerequisites: {project_name}",
        "",
        "## 1) What is used in this project",
        f"- Tech stack: {', '.join(stack) if stack else 'Not enough data'}",
        f"- Dependency manifests found: {len(dependencies)}",
        "",
        "## 2) Basic prerequisites",
    ]

    for req in prerequisites:
        lines.append(f"- {req}")

    lines.extend(["", "## 3) Key dependencies"])
    if dependencies:
        lines.extend(_top_dependencies(dependencies))
    else:
        lines.append("- No common dependency files were detected.")

    lines.extend([
        "",
        "## 4) Quick setup idea",
        "- Clone the repo",
        "- Install dependencies based on the detected manifest",
        "- Run the project using its normal start/test command",
    ])

    return "\n".join(lines)

