"""Allow `python -m mcjig` as well as the `mcjig` console script.

The console script is the ergonomic path, but it only exists after a successful
install that put a shim on PATH. People reach for `python -m mcjig` when that
did not happen -- inside a venv whose bin/ is not on PATH, from a checkout, or
under an IDE runner. Without this file that fallback fails with a confusing
"No module named mcjig.__main__; 'mcjig' is a package and cannot be directly
executed", which reads like a broken install rather than a missing entry point.
"""

from __future__ import annotations

import sys

from mcjig.cli import main

if __name__ == "__main__":
    sys.exit(main())
