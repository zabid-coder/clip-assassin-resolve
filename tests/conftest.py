"""Keep all test databases and library state separate from the user's app data."""
import atexit
import os
from pathlib import Path
import shutil
import tempfile

_test_dir = tempfile.mkdtemp(prefix="clip-assassin-tests-")
atexit.register(shutil.rmtree, _test_dir, True)
os.environ["CLIP_ASSASSIN_DB_PATH"] = str(Path(_test_dir) / "settings.db")
