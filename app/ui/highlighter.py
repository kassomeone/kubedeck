"""Lightweight syntax highlighters for YAML manifests and `kubectl describe` output."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat


def _fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Weight.DemiBold)
    if italic:
        f.setFontItalic(True)
    return f


class YamlHighlighter(QSyntaxHighlighter):
    """Subtle GitHub-Dark inspired YAML syntax highlighter."""

    _KEY_RE = re.compile(r"^(\s*(?:-\s+)?)([A-Za-z0-9_.\-/]+)(\s*:)")
    _STR_RE = re.compile(r'("[^"\\]*(?:\\.[^"\\]*)*"|\'[^\']*\')')
    _BOOL_RE = re.compile(r":\s+(true|false|null|True|False|None)\b")
    _NUM_RE = re.compile(r":\s+(-?\d+(?:\.\d+)?)(?=\s|$)")
    _COMMENT_RE = re.compile(r"(^|\s)(#.*)$")

    def __init__(self, document) -> None:
        super().__init__(document)
        self.key_fmt = _fmt("#79C0FF")
        self.str_fmt = _fmt("#A5D6FF")
        self.bool_fmt = _fmt("#FFAB70", bold=True)
        self.num_fmt = _fmt("#F2CC60")
        self.comment_fmt = _fmt("#6E7681", italic=True)
        self.punct_fmt = _fmt("#6E7681")

    def highlightBlock(self, text: str) -> None:
        # Comments first (override handled below? keep simple: check comment index)
        comment_start = -1
        m_c = self._COMMENT_RE.search(text)
        if m_c:
            comment_start = m_c.start(2)

        m_k = self._KEY_RE.match(text)
        if m_k and (comment_start < 0 or m_k.start(2) < comment_start):
            if m_k.group(1).strip() == "-":
                self.setFormat(m_k.start(1), len(m_k.group(1)), self.punct_fmt)
            self.setFormat(m_k.start(2), len(m_k.group(2)), self.key_fmt)
            self.setFormat(m_k.start(3), len(m_k.group(3)), self.punct_fmt)

        for m in self._STR_RE.finditer(text):
            if comment_start >= 0 and m.start() >= comment_start:
                continue
            self.setFormat(m.start(), m.end() - m.start(), self.str_fmt)

        for m in self._BOOL_RE.finditer(text):
            if comment_start >= 0 and m.start(1) >= comment_start:
                continue
            self.setFormat(m.start(1), len(m.group(1)), self.bool_fmt)

        for m in self._NUM_RE.finditer(text):
            if comment_start >= 0 and m.start(1) >= comment_start:
                continue
            self.setFormat(m.start(1), len(m.group(1)), self.num_fmt)

        if comment_start >= 0:
            self.setFormat(comment_start, len(text) - comment_start, self.comment_fmt)


class DescribeHighlighter(QSyntaxHighlighter):
    """Highlights keys, section headers, and status words in `kubectl describe` output."""

    _KEY_RE = re.compile(r"^(\s*)([A-Za-z][A-Za-z0-9 _\-/]*:)(\s|$)")
    _GOOD_RE = re.compile(r"\b(Running|Ready|True|Active|Succeeded|Normal|Scheduled|Initialized|Pulled|Created|Started)\b")
    _WARN_RE = re.compile(r"\b(Pending|Warning|Terminating|ContainerCreating|Waiting|BackOff)\b")
    _BAD_RE = re.compile(r"\b(Failed|Error|CrashLoopBackOff|ImagePullBackOff|ErrImagePull|OOMKilled|NotReady|False|Evicted|Unhealthy)\b")

    def __init__(self, document) -> None:
        super().__init__(document)
        self.key_fmt = _fmt("#79C0FF", bold=True)
        self.good_fmt = _fmt("#4ADE80", bold=True)
        self.warn_fmt = _fmt("#FBBF24", bold=True)
        self.bad_fmt = _fmt("#F87171", bold=True)

    def highlightBlock(self, text: str) -> None:
        m = self._KEY_RE.match(text)
        if m:
            self.setFormat(m.start(2), len(m.group(2)), self.key_fmt)
        for rx, fmt in (
            (self._GOOD_RE, self.good_fmt),
            (self._WARN_RE, self.warn_fmt),
            (self._BAD_RE, self.bad_fmt),
        ):
            for match in rx.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class LogHighlighter(QSyntaxHighlighter):
    """Lightweight highlighter for Kubernetes pod logs (timestamps + log levels)."""

    _TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")
    _ERR_RE = re.compile(r"\b(ERROR|FATAL|CRITICAL|CRIT|PANIC|EXCEPTION|TRACEBACK)\b", re.IGNORECASE)
    _WARN_RE = re.compile(r"\b(WARN|WARNING)\b", re.IGNORECASE)
    _INFO_RE = re.compile(r"\b(INFO)\b", re.IGNORECASE)
    _DEBUG_RE = re.compile(r"\b(DEBUG|TRACE)\b", re.IGNORECASE)

    def __init__(self, document) -> None:
        super().__init__(document)
        self.ts_fmt = _fmt("#58A6FF")
        self.err_fmt = _fmt("#F87171", bold=True)
        self.warn_fmt = _fmt("#FBBF24", bold=True)
        self.info_fmt = _fmt("#4ADE80", bold=True)
        self.debug_fmt = _fmt("#6E7681")

    def highlightBlock(self, text: str) -> None:
        m = self._TS_RE.match(text)
        if m:
            self.setFormat(m.start(), m.end() - m.start(), self.ts_fmt)
        for rx, fmt in (
            (self._DEBUG_RE, self.debug_fmt),
            (self._INFO_RE, self.info_fmt),
            (self._WARN_RE, self.warn_fmt),
            (self._ERR_RE, self.err_fmt),
        ):
            for match in rx.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)
