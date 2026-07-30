"""Load BaseTool from trase-os-sdk when available, else local shim."""

try:
    from trase_os_sdk.tools import BaseTool
except ImportError:  # pragma: no cover - local dev without private SDK
    from tools.sdk_compat import BaseTool

__all__ = ["BaseTool"]
