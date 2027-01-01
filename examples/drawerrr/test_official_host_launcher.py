"""Trusted launcher tests; no public-case authorization issuance."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from run_official_v2 import HOST_BUNDLE_ENV, evaluation_env


class OfficialHostLauncherTests(unittest.TestCase):
    def test_default_scrubs_inherited_authority_in_all_profiles(self):
        with patch.dict(os.environ, {HOST_BUNDLE_ENV: "/untrusted/ambient"}):
            for profile in ("official_", "host_capability_", "delegated_", "user_delegation_"):
                self.assertNotIn(HOST_BUNDLE_ENV, evaluation_env(profile))
            self.assertEqual(os.environ[HOST_BUNDLE_ENV], "/untrusted/ambient")

    def test_explicit_path_only_for_host_capability(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text("{}", encoding="utf-8")
            path.chmod(0o600)
            for profile in ("official_", "delegated_", "user_delegation_"):
                with self.assertRaises(ValueError):
                    evaluation_env(profile, path)
            self.assertEqual(evaluation_env("host_capability_", path)[HOST_BUNDLE_ENV], str(path))

    def test_invalid_paths_do_not_become_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                evaluation_env("host_capability_", Path(tmp) / "missing")
        with self.assertRaises(ValueError):
            evaluation_env("host_capability_", Path("relative.json"))

    @unittest.skipUnless(os.name == "posix", "POSIX owner and mode check")
    def test_nonprivate_and_symlink_bundle_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text("{}", encoding="utf-8")
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                evaluation_env("host_capability_", path)
            path.chmod(0o600)
            link = Path(tmp) / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                evaluation_env("host_capability_", link)


if __name__ == "__main__":
    unittest.main()
