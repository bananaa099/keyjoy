# Tests for driver.py. msiexec and the real driver are never touched: everything that would
# install something is mocked, so these are safe to run on any machine (admin or not).
import os
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import driver  # noqa: E402


class DriverInstall(unittest.TestCase):
    def test_bundled_installer_is_found(self):
        path = driver.msi_path()
        self.assertIsNotNone(path)
        self.assertTrue(path.lower().endswith(".msi"))
        self.assertTrue(os.path.isfile(path))

    def test_nothing_is_installed_when_driver_already_works(self):
        with mock.patch.object(driver, "is_available", return_value=True), \
             mock.patch.object(driver.subprocess, "run") as run:
            ok, _ = driver.install()
        self.assertTrue(ok)
        run.assert_not_called()

    def test_needs_admin_rights(self):
        with mock.patch.object(driver, "is_available", return_value=False), \
             mock.patch.object(driver, "is_admin", return_value=False), \
             mock.patch.object(driver.subprocess, "run") as run:
            ok, msg = driver.install()
        self.assertFalse(ok)
        self.assertIn("administrator", msg.lower())
        run.assert_not_called()

    def test_successful_install(self):
        # Not available before msiexec runs, available right after.
        states = iter([False, True])
        with mock.patch.object(driver, "is_available", side_effect=lambda: next(states)), \
             mock.patch.object(driver, "is_admin", return_value=True), \
             mock.patch.object(driver.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 0)) as run:
            ok, msg = driver.install()
        self.assertTrue(ok, msg)
        args = run.call_args[0][0]
        self.assertEqual(args[:2], ["msiexec", "/i"])
        self.assertIn("/qn", args)

    def test_installer_failure_is_reported(self):
        with mock.patch.object(driver, "is_available", return_value=False), \
             mock.patch.object(driver, "is_admin", return_value=True), \
             mock.patch.object(driver.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 1603)):
            ok, msg = driver.install()
        self.assertFalse(ok)
        self.assertIn("1603", msg)

    def test_installer_timeout_is_reported(self):
        with mock.patch.object(driver, "is_available", return_value=False), \
             mock.patch.object(driver, "is_admin", return_value=True), \
             mock.patch.object(driver.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("msiexec", 1)):
            ok, msg = driver.install()
        self.assertFalse(ok)
        self.assertIn("too long", msg)


if __name__ == "__main__":
    unittest.main()
