"""Tests for the local/CI validation harness."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.ci.model_licence_gate import find_bundled_weights
from tools.ci.validate import (
    bash_script_path,
    check_adr_index,
    check_ai_build,
    check_desktop_accessibility,
    check_desktop_manifest,
    check_desktop_session_actions,
    check_licences,
    check_openapi,
    check_python_sources,
    check_support_policy,
    check_validation_matrix,
    check_wsl_config,
)


class TestValidation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_adr_index_detects_unlisted_adr(self):
        adr_dir = self.root / "docs" / "adr"
        adr_dir.mkdir(parents=True)
        (adr_dir / "README.md").write_text(
            "| ADR | Decision | Status |\n|---|---|---|\n", encoding="utf-8"
        )
        (adr_dir / "0001-test.md").write_text(
            "# ADR-0001\n- Status: Accepted\n\n## Decision\nTest.\n", encoding="utf-8"
        )
        self.assertTrue(check_adr_index(self.root).errors)

        (adr_dir / "README.md").write_text(
            "| ADR | Decision | Status |\n|---|---|---|\n"
            "| [0001](0001-test.md) | Test | Accepted |\n",
            encoding="utf-8",
        )
        self.assertEqual(check_adr_index(self.root).errors, [])

    def test_openapi_detects_missing_schemas(self):
        api_dir = self.root / "docs" / "api"
        api_dir.mkdir(parents=True)
        (api_dir / "openapi.yaml").write_text(
            "openapi: 3.1.0\ninfo:\n  title: t\n  version: '0'\npaths: {}\n",
            encoding="utf-8",
        )
        errors = check_openapi(self.root).errors
        self.assertTrue(any("8 paths" in error for error in errors))
        self.assertTrue(any("schemas" in error for error in errors))

    def test_shipped_manifest_passes_licence_gate(self):
        self.assertEqual(check_licences().errors, [])

    def test_shipped_desktop_package_manifest_passes(self):
        self.assertEqual(check_desktop_manifest().errors, [])

    def test_shipped_validation_matrix_passes(self):
        self.assertEqual(check_validation_matrix().errors, [])

    def test_shipped_support_policy_passes(self):
        self.assertEqual(check_support_policy().errors, [])

    def test_desktop_manifest_detects_missing_app_package(self):
        desktop = self.root / "docs" / "desktop"
        desktop.mkdir(parents=True)
        (desktop / "licenses.json").write_text(
            json.dumps(
                {
                    "components": [
                        {"name": "KAOS shell", "spdx": "LGPL-3.0-or-later"}
                    ]
                }
            ),
            encoding="utf-8",
        )
        (desktop / "packages.json").write_text(
            json.dumps(
                {
                    "version": "0.1.0",
                    "policy": "ADR-0007",
                    "release_ready": False,
                    "packages": [
                        {
                            "name": "kaos-session",
                            "app_id": "kaos-session",
                            "component": "KAOS shell",
                            "spdx": "LGPL-3.0-or-later",
                            "adapters": ["native"],
                            "status": "planned",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        errors = check_desktop_manifest(self.root).errors
        self.assertTrue(any("no package declared" in error for error in errors))

    def test_shipped_desktop_accessibility_passes(self):
        self.assertEqual(check_desktop_accessibility().errors, [])

    def test_desktop_accessibility_detects_missing_marker(self):
        session = self.root / "tools" / "desktop" / "kaos-session"
        session.mkdir(parents=True)
        (session / "main.cpp").write_text("int main() { return 0; }\n", encoding="utf-8")
        errors = check_desktop_accessibility(self.root).errors
        self.assertTrue(any("setAccessibleName" in error for error in errors))
        self.assertTrue(any("German translation" in error for error in errors))

    def test_shipped_desktop_session_actions_pass(self):
        self.assertEqual(check_desktop_session_actions().errors, [])

    def test_desktop_session_actions_detect_missing_logind_call(self):
        session = self.root / "tools" / "desktop" / "kaos-session"
        session.mkdir(parents=True)
        (session / "main.cpp").write_text(
            "int main() { return 0; }\n", encoding="utf-8"
        )
        (session / "CMakeLists.txt").write_text(
            "project(kaos-session)\n", encoding="utf-8"
        )
        (self.root / "tools" / "desktop").mkdir(parents=True, exist_ok=True)
        (self.root / "tools" / "desktop" / "build-desktop.sh").write_text(
            "#!/usr/bin/env bash\n", encoding="utf-8"
        )
        errors = check_desktop_session_actions(self.root).errors
        self.assertTrue(any("QDBusConnection::systemBus" in error for error in errors))
        self.assertTrue(any("Qt6::DBus" in error for error in errors))
        self.assertTrue(any("libqt6dbus6" in error for error in errors))

    def test_desktop_session_actions_require_explicit_argument_list(self):
        session = self.root / "tools" / "desktop" / "kaos-session"
        session.mkdir(parents=True)
        (session / "main.cpp").write_text(
            "\n".join(
                (
                    "QDBusConnection::systemBus",
                    "org.freedesktop.login1.Manager",
                    '"Lock"',
                    '"TerminateSession"',
                    '"Reboot"',
                    '"PowerOff"',
                    "--print-session-actions",
                    "manager.call(QDBus::Block, method, arguments);",
                )
            )
            + "\n",
            encoding="utf-8",
        )
        (session / "CMakeLists.txt").write_text(
            "target_link_libraries(kaos-session Qt6::DBus)\n", encoding="utf-8"
        )
        (self.root / "tools" / "desktop").mkdir(parents=True, exist_ok=True)
        (self.root / "tools" / "desktop" / "build-desktop.sh").write_text(
            "Depends: libqt6dbus6\n", encoding="utf-8"
        )
        errors = check_desktop_session_actions(self.root).errors
        self.assertTrue(any("callWithArgumentList" in error for error in errors))

    def test_ai_build_check_detects_missing_pin(self):
        ai_dir = self.root / "tools" / "ai"
        ai_dir.mkdir(parents=True)
        (ai_dir / "build-llama.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        (ai_dir / "README.md").write_text("# test\n", encoding="utf-8")
        errors = check_ai_build(self.root).errors
        self.assertTrue(any("does not pin llama.cpp commit" in error for error in errors))

    def test_wsl_config_accepts_shipped_files(self):
        self.assertEqual(check_wsl_config().errors, [])

    def test_wsl_config_rejects_object_profiles(self):
        config_dir = self.root / "tools" / "build" / "config"
        config_dir.mkdir(parents=True)
        (config_dir / "wsl-distribution.conf").write_text(
            "[oobe]\ncommand=/etc/kaos/oobe.sh\ndefaultUid=1000\ndefaultName=KAOS\n"
            "[shortcut]\nenabled=true\nicon=/usr/lib/wsl/kaos.ico\n"
            "[windowsterminal]\nenabled=true\nProfileTemplate=/usr/lib/wsl/kaos-terminal-profile.json\n",
            encoding="utf-8",
        )
        (config_dir / "kaos-terminal-profile.json").write_text(
            '{"profiles": {"defaults": {}}, "schemes": []}', encoding="utf-8"
        )
        errors = check_wsl_config(self.root).errors
        self.assertTrue(any("profiles' must be an array" in error for error in errors))

    def test_bash_script_path(self):
        path = self.root / "tools" / "build" / "build-wsl.sh"
        converted = bash_script_path(path)
        if os.name == "nt":
            self.assertTrue(converted.startswith("/mnt/"))
            self.assertTrue(converted.endswith("/tools/build/build-wsl.sh"))
        else:
            self.assertEqual(converted, path.resolve().as_posix())

    def test_python_syntax_check(self):
        package = self.root / "kaos"
        package.mkdir()
        (package / "good.py").write_text("x = 1\n", encoding="utf-8")
        (package / "bad.py").write_text("def broken(:\n", encoding="utf-8")
        errors = check_python_sources(self.root).errors
        self.assertEqual(len(errors), 1)
        self.assertIn("bad.py", errors[0])


class TestModelLicenceGate(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def touch(self, relative: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")

    def test_system_bin_is_not_model_weights(self):
        self.touch("usr/lib/udev/hwdb.bin")
        self.touch("usr/share/misc/firmware.bin")
        self.assertEqual(find_bundled_weights(self.root), [])

    def test_model_formats_are_detected_anywhere(self):
        self.touch("etc/kaos/models/tiny.gguf")
        self.touch("opt/kaos/models/tiny.safetensors")
        weights = [path.relative_to(self.root).as_posix() for path in find_bundled_weights(self.root)]
        self.assertEqual(
            weights,
            ["etc/kaos/models/tiny.gguf", "opt/kaos/models/tiny.safetensors"],
        )

    def test_bin_in_model_directory_is_detected(self):
        self.touch("opt/kaos/models/weights.bin")
        self.touch("models/extra.bin")
        self.assertEqual(len(find_bundled_weights(self.root)), 2)


if __name__ == "__main__":
    unittest.main()
