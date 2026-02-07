from __future__ import annotations

import html


def escape_html(value: str | None, default: str = "") -> str:
    if not value:
        return default
    return html.escape(value)
