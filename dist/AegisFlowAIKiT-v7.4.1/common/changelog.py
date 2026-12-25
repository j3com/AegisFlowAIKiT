import datetime
import re


def bump_semver(version: str, part: str) -> str:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)$", version)
    if not match:
        raise ValueError(f"不支持的版本号格式: {version} (期望 X.Y.Z)")
    major, minor, patch = map(int, match.groups())
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def build_changelog_section(new_version: str, raw_commits: list[str]) -> str:
    today = datetime.date.today().isoformat()
    buckets = {
        "feat": ("✨ 新功能 (Features)", []),
        "fix": ("🐛 问题修复 (Bug Fixes)", []),
        "perf": ("⚡ 性能优化 (Performance)", []),
        "refactor": ("♻️ 代码重构 (Refactoring)", []),
        "docs": ("📝 文档更新 (Documentation)", []),
        "chore": ("🔧 工程与构建 (Chores & CI)", []),
        "other": ("📦 其他变更 (Other Changes)", []),
    }

    pattern = re.compile(r"^([a-zA-Z]+)(?:\(([^)]+)\))?(!)?:\s*(.+)$")
    for item in raw_commits:
        short_hash, _, subject = item.partition("|")
        m = pattern.match(subject.strip())
        if m:
            ctype = m.group(1).lower()
            scope = f"**{m.group(2)}**: " if m.group(2) else ""
            breaking = "⚠️ **[BREAKING]** " if m.group(3) else ""
            desc = m.group(4)
            entry = f"- {breaking}{scope}{desc} (`{short_hash}`)"
            if ctype in buckets:
                buckets[ctype][1].append(entry)
            else:
                buckets["other"][1].append(entry)
        else:
            buckets["other"][1].append(f"- {subject.strip()} (`{short_hash}`)")

    lines = [f"## [v{new_version}] - {today}", ""]
    has_any = False
    for _, (title, items) in buckets.items():
        if items:
            has_any = True
            lines.append(f"### {title}")
            lines.extend(items)
            lines.append("")

    if not has_any:
        lines.append("- 初始化版本发布与工程基线更新。")
        lines.append("")

    return "\n".join(lines)


