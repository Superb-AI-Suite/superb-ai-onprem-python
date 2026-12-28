"""Helper that makes a DeprecationWarning point at the caller's own code.

Python's default filters show a DeprecationWarning only when it is attributed to
``__main__``. A warning raised inside the SDK (or inside pydantic while it
validates an SDK model) is attributed to the SDK file and stays hidden. This
helper attributes the warning to the first frame outside ``spb_onprem``,
``pydantic`` and ``pydantic_core``. It works on every supported Python
(``skip_file_prefixes`` needs 3.12).
"""
import sys
import warnings
from typing import Optional

_INTERNAL_PACKAGES = ("spb_onprem", "pydantic", "pydantic_core")


def _is_internal(module_name: Optional[str]) -> bool:
    if not module_name:
        return False
    return any(
        module_name == package or module_name.startswith(package + ".")
        for package in _INTERNAL_PACKAGES
    )


def warn_deprecated(message: str) -> None:
    """Emit a DeprecationWarning attributed to the first caller frame outside the SDK."""
    frame = sys._getframe(1)
    while frame is not None and _is_internal(frame.f_globals.get("__name__")):
        frame = frame.f_back
    if frame is None:
        warnings.warn(message, DeprecationWarning, stacklevel=2)
        return
    module_globals = frame.f_globals
    warnings.warn_explicit(
        message,
        DeprecationWarning,
        filename=frame.f_code.co_filename,
        lineno=frame.f_lineno,
        module=module_globals.get("__name__", "<unknown>"),
        registry=module_globals.setdefault("__warningregistry__", {}),
    )
