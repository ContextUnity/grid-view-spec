"""FastAPI host adapter."""

from grid_view_spec.backends.fastapi.router import mount_page
from grid_view_spec.backends.starlette.grid_view import GridView

__all__ = ["GridView", "mount_page"]
