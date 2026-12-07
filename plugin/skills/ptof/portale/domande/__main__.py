import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import domande  # noqa: E402

try:
    domande.main(sys.argv[1:])
except (ValueError, OSError) as e:   # a school's file malformed or missing: said plainly
    sys.exit(f"domande: {e.__class__.__name__}: {e}")
