"""Showcases package.

Each module exports:
- load_<name>_page(request) -> FrozenPageData
- The corresponding dataclass if useful for typing.

This gives clean, explicit page distribution without magic.
"""

from demo.showcases.dashboard import load_dashboard_page
from demo.showcases.simple_table import load_simple_table_page

__all__ = [
    "load_dashboard_page",
    "load_simple_table_page",
]
