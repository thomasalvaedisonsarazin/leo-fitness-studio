"""Print the runtime dependencies from backend/pyproject.toml, one per line."""

import sys
import tomllib

with open(sys.argv[1], "rb") as f:
    sys.stdout.write("\n".join(tomllib.load(f)["project"]["dependencies"]) + "\n")
