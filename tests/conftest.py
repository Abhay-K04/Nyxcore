"""Keeps the tests away from the user's real NYXCORE profiles and settings.

Importing nyxcore.api.server opens the profiles and settings folders under %APPDATA% at once, so
APPDATA has to point at an empty temporary folder before any test module is imported.
"""

import atexit
import os
import shutil
import tempfile

TEST_APPDATA = tempfile.mkdtemp(prefix="nyxcore-tests-")
os.environ["APPDATA"] = TEST_APPDATA
atexit.register(shutil.rmtree, TEST_APPDATA, ignore_errors=True)
