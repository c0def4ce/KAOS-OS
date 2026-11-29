"""Tests for the target/profile separation in KAOS.txt section 3.1."""

from __future__ import annotations

import unittest

from kaos.profiles import get_profile, list_profiles


class TestProfiles(unittest.TestCase):
    def test_three_profiles_per_target(self):
        self.assertEqual(len(list_profiles()), 6)
        self.assertEqual(len(list_profiles("wsl")), 3)
        self.assertEqual(len(list_profiles("native")), 3)

    def test_developer_profile(self):
        profile = get_profile("wsl", "developer")
        self.assertIsNotNone(profile)
        self.assertIn("developer", profile.package_groups)
        self.assertIn("gpu-dev", profile.package_groups)
        self.assertIn("gpu", profile.api_domains)
        self.assertEqual(profile.desktop_session, "wslg-app")

    def test_native_desktop_uses_kaos_shell(self):
        profile = get_profile("native", "desktop")
        self.assertEqual(profile.desktop_session, "kaos-shell")
        self.assertIn("kaos-shell", profile.package_groups)

    def test_unknown_profile(self):
        self.assertIsNone(get_profile("wsl", "unknown"))


if __name__ == "__main__":
    unittest.main()
