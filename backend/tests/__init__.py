"""Test package. Every test uses a throw-away data folder so the real uploads,
results and database are never touched.  This must run before ``app`` is imported."""
import atexit
import os
import shutil
import tempfile

_TMP = tempfile.mkdtemp(prefix="imageguard_tests_")
os.environ["IMAGEGUARD_DATA_DIR"] = _TMP
atexit.register(lambda: shutil.rmtree(_TMP, ignore_errors=True))
