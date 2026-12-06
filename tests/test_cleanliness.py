"""project-showcase 全仓洁净度、UTF-8 编码与离线自包含门禁测试（test_cleanliness.py）。

验证项：
1. 全仓源码、文档与示例中严禁出现任何硬编码本机用户目录路径；
2. resources/ 与 examples/ 中严禁包含任何外部脚本、样式、字体或图片 CDN 外链；
3. 全部文本文件均为合法 UTF-8 编码。
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

IGNORED_DIRS = {
    ".git",
    "__pycache__",
    "dist",
    "out",
    "tmp",
    ".venv",
    "venv",
    "node_modules",
}

TEXT_EXTENSIONS = {".py", ".js", ".mjs", ".css", ".html", ".htm", ".md", ".json", ".svg"}

# 使用拼接构造路径检测模式，避免本测试文件自身包含敏感字面量
_WIN_USER_PREFIX = "C:" + "\\" + "Users" + "\\"
_WIN_USER_SLASH = "C:/" + "Users/"
_MAC_USER_PREFIX = "/Users" + "/"
_FORBIDDEN_PATH_PATTERNS = (
    _WIN_USER_PREFIX,
    _WIN_USER_SLASH,
    _MAC_USER_PREFIX,
)

# 禁止在 resources/ 与 examples/ 中出现的外部脚本、样式、字体、CDN 资源引用
_EXT_RESOURCE_PATTERNS = (
    re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']https?://", re.IGNORECASE),
    re.compile(r"<link\b[^>]*\bhref\s*=\s*[\"']https?://", re.IGNORECASE),
    re.compile(r"@import\s+(?:url\(\s*)?[\"']?https?://", re.IGNORECASE),
    re.compile(r"url\(\s*[\"']?https?://", re.IGNORECASE),
    re.compile(
        r"https?://[^\"'\s]*(?:unpkg\.com|jsdelivr\.net|cdnjs\.cloudflare\.com|fonts\.googleapis\.com|fonts\.gstatic\.com|cdn\.tailwindcss\.com)",
        re.IGNORECASE,
    ),
)


def _iter_repo_text_files(base_dir: Path) -> list[Path]:
    """遍历指定目录下所有受检文本文件（自动跳过构建噪音目录）。"""
    results: list[Path] = []
    if not base_dir.exists():
        return results
    for path in base_dir.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in TEXT_EXTENSIONS:
            results.append(path)
    return sorted(results)


class TestCleanliness(unittest.TestCase):
    """全仓纯净性与离线自包含门禁测试。"""

    def test_all_text_files_valid_utf8(self) -> None:
        """所有文本源文件必须为合法 UTF-8 编码。"""
        files = _iter_repo_text_files(REPO_ROOT)
        self.assertGreater(len(files), 10)
        for path in files:
            try:
                path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                self.fail(f"文件不是合法 UTF-8 编码: {path.relative_to(REPO_ROOT)} ({exc})")

    def test_no_hardcoded_local_user_paths(self) -> None:
        """全仓严禁出现任何硬编码本机用户目录路径。"""
        violations: list[str] = []
        for path in _iter_repo_text_files(REPO_ROOT):
            text = path.read_text(encoding="utf-8")
            for pat in _FORBIDDEN_PATH_PATTERNS:
                if pat in text:
                    violations.append(f"{path.relative_to(REPO_ROOT)} 包含敏感路径前缀 `{pat}`")
        self.assertEqual(violations, [], "检测到硬编码本机路径:\n" + "\n".join(violations))

    def test_resources_and_examples_zero_external_cdn(self) -> None:
        """resources/ 与 examples/ 中严禁任何外部脚本、样式、字体或 CDN 链接。"""
        targets = [
            REPO_ROOT / "skills" / "project-showcase" / "resources",
            REPO_ROOT / "skills" / "project-showcase" / "examples",
        ]
        violations: list[str] = []
        for base in targets:
            for path in _iter_repo_text_files(base):
                text = path.read_text(encoding="utf-8")
                for regex in _EXT_RESOURCE_PATTERNS:
                    m = regex.search(text)
                    if m:
                        violations.append(
                            f"{path.relative_to(REPO_ROOT)} 命中外链资源: {m.group(0)}"
                        )
        self.assertEqual(violations, [], "检测到禁止的外部资源引用:\n" + "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
