#!/usr/bin/env python3
"""ba: the BA skills helper. Standard library only; there is nothing to install.

This file only starts the helper. The helper is the parts in ba_parts/, beside this file; each part says at its top
which others it uses (ADR 0065). Run it as `python3 <this file> <operation>`; with no operation it lists them.
"""
import os
import sys

sys.dont_write_bytecode = True  # a plugin folder is left as it was found
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from ba_parts import cli  # noqa: E402
except ModuleNotFoundError as e:  # ba.py copied out alone: its parts are not beside it
    if e.name != "ba_parts":
        raise
    print("ba was not run: the helper needs its ba_parts folder beside ba.py, and %s has none. Copy the whole helper folder of "
          "the plugin, not ba.py alone, then run the same command again." % os.path.dirname(os.path.abspath(__file__)), file=sys.stderr)
    sys.exit(2)

if __name__ == "__main__":
    sys.exit(cli.main())
