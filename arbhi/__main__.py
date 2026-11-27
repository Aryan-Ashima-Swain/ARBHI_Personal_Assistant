"""Allow running ARBHI via `python -m arbhi`."""

import sys
from arbhi.main import main

if __name__ == "__main__":
    sys.exit(main())
