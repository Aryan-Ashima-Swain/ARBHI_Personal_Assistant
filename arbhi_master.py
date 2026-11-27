"""Compatibility entry point forwarding to arbhi.main."""

import sys
from arbhi.main import main

if __name__ == "__main__":
    sys.exit(main())
