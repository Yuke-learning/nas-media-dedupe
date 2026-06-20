#!/usr/bin/env python3
from __future__ import annotations

import sys

from media_dedupe.cli import main


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main(["menu"])
    else:
        main()

