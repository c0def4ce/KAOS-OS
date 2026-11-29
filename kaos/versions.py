"""Version comparison helpers shared by KAOS modules."""

from __future__ import annotations

import re


def numeric_parts(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", value or ""))


def version_at_least(actual: str, expected: str) -> bool:
    """Compare versions by numeric components: 25H2 -> (25, 2)."""
    left = numeric_parts(actual)
    right = numeric_parts(expected)
    if not left or not right:
        return False
    width = max(len(left), len(right))
    left += (0,) * (width - len(left))
    right += (0,) * (width - len(right))
    return left >= right
