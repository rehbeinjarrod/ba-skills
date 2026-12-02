"""Head: where the helper lives and which release it is. Standard library only.

Owns HERE, the folder of the helper (the folder that holds ba.py, ba_parts/ and house/), and RELEASE. Every part
finds the helper's own files from HERE, never from the current folder. Uses no other part.
"""

USES = ()

import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # this file is in helper/ba_parts/
# Which release this is (ADR 0052). In the workshop it is no release and says so; the release build writes this one
# line from the changelog (tools/release.py). Nothing else says the release: no tag, no network, no other file.
RELEASE = "0.5.0"
