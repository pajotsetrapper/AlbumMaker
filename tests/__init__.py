"""The tests never touch the real AlbumMaker settings: the config folder is a temporary one.

Without this, the desktop-app tests (which build windows and save their settings) overwrite
the settings file of the person running them, including their list of trip folders.
"""
import atexit
import os
import shutil
import tempfile

if "ALBUMMAKER_CONFIG_DIR" not in os.environ:
    _config_dir = tempfile.mkdtemp(prefix="albummaker-test-config-")
    os.environ["ALBUMMAKER_CONFIG_DIR"] = _config_dir
    atexit.register(shutil.rmtree, _config_dir, ignore_errors=True)
