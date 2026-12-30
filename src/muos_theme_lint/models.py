"""Data models shared across muos-theme-lint."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SEVERITIES = ("error", "warning")


@dataclass(frozen=True)
class Finding:
    """One lint finding.

    ``severity`` is ``'error'`` or ``'warning'``; ``code`` is a stable
    machine-readable identifier (e.g. ``PLUTOSVG_MISSING_VIEWBOX``);
    ``message`` is human-readable; ``path`` is a display path (theme
    relative where available).
    """

    severity: str
    code: str
    message: str
    path: str = ""

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(
                f"severity must be one of {SEVERITIES}, got {self.severity!r}"
            )
        if not self.code:
            raise ValueError("code must not be empty")

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "path": self.path,
        }

    def __str__(self) -> str:
        safe_path = self.path.replace("\r", "\\r").replace("\n", "\\n")
        safe_msg = self.message.replace("\r", "\\r").replace("\n", "\\n")
        location = f"{safe_path}: " if safe_path else ""
        return f"[{self.severity}] {location}{self.code}: {safe_msg}"


@dataclass
class LintReport:
    """Aggregate result of a theme lint run."""

    theme_dir: str
    errors: list[Finding] = field(default_factory=list)
    warnings: list[Finding] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def add(self, finding: Finding) -> None:
        if finding.severity == "error":
            self.errors.append(finding)
        else:
            self.warnings.append(finding)

    def extend(self, findings: list[Finding] | tuple[Finding, ...]) -> None:
        for finding in findings:
            self.add(finding)

    @property
    def ok(self) -> bool:
        """True when there are no errors (warnings do not break ``ok``)."""
        return not self.errors

    def exit_code(self, strict: bool = False) -> int:
        """0 when the run is acceptable, 1 on errors (or warnings in strict)."""
        if self.errors:
            return 1
        if strict and self.warnings:
            return 1
        return 0

    def to_dict(self, strict: bool = False) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "strict": strict,
            "passed": self.exit_code(strict=strict) == 0,
            "theme_dir": self.theme_dir,
            "errors": [finding.to_dict() for finding in self.errors],
            "warnings": [finding.to_dict() for finding in self.warnings],
            "stats": self.stats,
        }
