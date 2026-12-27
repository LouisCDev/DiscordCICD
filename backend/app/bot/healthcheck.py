"""Container health check: fails if the bot has not been connected recently."""

import os
import sys
import tempfile
import time

HEARTBEAT_FILE = os.path.join(tempfile.gettempdir(), "bot_heartbeat")

if __name__ == "__main__":
    try:
        age = time.time() - os.path.getmtime(HEARTBEAT_FILE)
    except OSError:
        sys.exit(1)
    sys.exit(0 if age < 60 else 1)
