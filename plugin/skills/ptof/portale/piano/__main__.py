import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import piano  # noqa: E402

try:
    piano.main(sys.argv[1:])
except (ValueError, OSError) as e:   # a school's file malformed or missing: said plainly
    sys.exit(f"piano: {e.__class__.__name__}: {e}")
