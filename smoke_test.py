from pathlib import Path

from project_analyzer import analyze_local_project


if __name__ == "__main__":
    report = analyze_local_project(Path.cwd())
    assert "# Project Prerequisites" in report
    assert "## 2) Basic prerequisites" in report
    print("Smoke test passed.")
    print(report.splitlines()[0])

