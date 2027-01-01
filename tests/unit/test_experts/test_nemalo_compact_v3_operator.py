"""CLI contract tests using disposable roots; no native/model execution."""

import json
import shutil
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from click.testing import CliRunner

from deepr.cli.commands.semantic import expert_nemalo_v3_cmd as cli

from . import test_nemalo_compact_v3_retention as fixtures


class CompactV3OperatorTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.RetentionTests("test_success_private_exact_and_repeat")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        self.experts = f.base / "experts"
        self.experts.mkdir(mode=0o700)
        self.expert = self.experts / "synthetic_expert"
        self.expert.mkdir(mode=0o700)
        self.profile = self.expert / "profile.json"
        self.profile.write_text(
            json.dumps({"name": "Synthetic Expert", "vector_store_id": "local", "schema_version": 5}), encoding="utf-8"
        )
        self.profile.chmod(0o600)
        self.dest = self.expert / cli.PRIVATE_ROOT
        self.capture = f.base / "capture.json"
        self.capture.write_bytes(f.raw)
        self.capture.chmod(0o600)
        self.argv = [
            "Synthetic Expert",
            "--from-json",
            str(self.capture),
            "--library",
            str(f.library),
            "--asset",
            f.req.asset_id,
            "--nemalo",
            str(f.exe),
            "--nemalo-sha256",
            f.req.executable_sha256,
            "--config",
            str(f.cfg),
            "--json",
        ]
        self.runner = CliRunner()
        # Store discovery only, not profile identity/retention logic.
        self.store = patch.object(cli, "ExpertStore", return_value=SimpleNamespace(base_path=self.experts))
        self.store.start()
        self.addCleanup(self.store.stop)

    def invoke(self, *extra, argv=None):
        result = self.runner.invoke(cli.expert_retain_nemalo_v3, [*(self.argv if argv is None else argv), *extra])
        return result, json.loads(result.output)

    def preview(self):
        result, row = self.invoke()
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(row["status"], "preview")
        self.assertFalse(row["native_replayed"])
        self.assertFalse(row["record_written"])
        return row

    def test_preview_and_apply_and_repeat(self):
        with patch.object(cli.r, "_native_replay", return_value=self.fixture.raw) as native:
            p = self.preview()
            native.assert_not_called()
            self.assertFalse(self.dest.exists())
            self.assertEqual(p["plan"]["asset_id"], self.fixture.req.asset_id)
            self.assertEqual(p["plan"]["reference"], self.fixture.req.reference)
            self.assertEqual(p["plan"]["unit"], 0)
            self.assertEqual(p["plan"]["native_argv"][-2:], ["--config", str(self.fixture.cfg)])
            result, a = self.invoke("--apply", p["plan_sha256"])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertTrue(a["created"])
            self.assertFalse(a["corpus_indexed"])
            records = list((self.dest / cli.r.DIRECTORY).iterdir())
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].stat().st_mode & 0o777, 0o600)
            p2 = self.preview()
            self.assertNotEqual(p["plan_sha256"], p2["plan_sha256"])
            self.assertEqual(p["plan"]["retention_scope_id"], p2["plan"]["retention_scope_id"])
            result, b = self.invoke("--apply", p2["plan_sha256"])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertFalse(b["created"])
            self.assertEqual(a["record_id"], b["record_id"])
            self.assertEqual(native.call_count, 2)
            self.assertEqual(len(list((self.dest / cli.r.DIRECTORY).iterdir())), 1)
        self.assertFalse((self.expert / "corpus").exists())

    def test_wrong_digest_and_changed_profile_no_write(self):
        with patch.object(cli.r, "_native_replay") as native:
            p = self.preview()
            result, row = self.invoke("--apply", "0" * 64)
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["reason"], "preview_plan_mismatch")
            self.profile.write_text(
                json.dumps(
                    {
                        "name": "Synthetic Expert",
                        "vector_store_id": "local",
                        "schema_version": 5,
                        "description": "updated",
                    }
                ),
                encoding="utf-8",
            )
            result, row = self.invoke("--apply", p["plan_sha256"])
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["reason"], "preview_plan_mismatch")
            native.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_capture_and_binary_mismatch_no_write(self):
        for flag, value in (("--asset", "sha256:" + "0" * 64), ("--nemalo-sha256", "0" * 64)):
            argv = list(self.argv)
            argv[argv.index(flag) + 1] = value
            with patch.object(cli.r, "_native_replay") as native:
                result, row = self.invoke(argv=argv)
                self.assertEqual(result.exit_code, 1)
                self.assertEqual(row["status"], "held")
                native.assert_not_called()
            self.assertFalse(self.dest.exists())

    def test_destination_symlink_and_native_failure_hold(self):
        elsewhere = self.fixture.base / "elsewhere"
        elsewhere.mkdir(mode=0o700)
        self.dest.symlink_to(elsewhere)
        with patch.object(cli.r, "_native_replay") as native:
            result, row = self.invoke()
            self.assertEqual(result.exit_code, 1)
            native.assert_not_called()
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.dest.unlink()
        p = self.preview()
        with patch.object(cli.r, "_native_replay", side_effect=cli.r.NativeRetentionError("child_failed")):
            result, row = self.invoke("--apply", p["plan_sha256"])
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["status"], "held")
        self.assertEqual(list((self.dest / cli.r.DIRECTORY).iterdir()), [])
        self.assertFalse((self.expert / "corpus").exists())

    def test_new_and_existing_destination_replacement_before_writer(self):
        actual = cli.r.retain_verified_compact_v3
        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    p = self.preview()
                    with patch.object(cli.r, "_native_replay", return_value=self.fixture.raw):
                        result, row = self.invoke("--apply", p["plan_sha256"])
                    self.assertEqual(result.exit_code, 0, result.output)
                p = self.preview()
                moved = self.expert / "moved-private"

                def swap(req, raw, *, moved=moved, **kwargs):
                    self.dest.rename(moved)
                    self.dest.mkdir(mode=0o700)
                    (self.dest / cli.r.DIRECTORY).mkdir(mode=0o700)
                    return actual(req, raw, **kwargs)

                with (
                    patch.object(cli.r, "retain_verified_compact_v3", side_effect=swap),
                    patch.object(cli.r, "_native_replay") as native,
                ):
                    result, row = self.invoke("--apply", p["plan_sha256"])
                    self.assertEqual(result.exit_code, 1)
                    self.assertEqual(row["status"], "held")
                    native.assert_not_called()
                self.assertEqual(list((self.dest / cli.r.DIRECTORY).iterdir()), [])
                originals = list((moved / cli.r.DIRECTORY).iterdir())
                self.assertEqual(len(originals), int(existing))
                shutil.rmtree(self.dest)
                shutil.rmtree(moved)

    def test_existing_output_child_replacement_before_writer(self):
        actual = cli.r.retain_verified_compact_v3
        p = self.preview()
        with patch.object(cli.r, "_native_replay", return_value=self.fixture.raw):
            result, row = self.invoke("--apply", p["plan_sha256"])
        self.assertEqual(result.exit_code, 0, result.output)
        p = self.preview()
        out = self.dest / cli.r.DIRECTORY
        moved = self.dest / "moved-output"

        def swap(req, raw, **kw):
            out.rename(moved)
            out.mkdir(mode=0o700)
            return actual(req, raw, **kw)

        with (
            patch.object(cli.r, "retain_verified_compact_v3", side_effect=swap),
            patch.object(cli.r, "_native_replay") as native,
        ):
            result, row = self.invoke("--apply", p["plan_sha256"])
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["status"], "held")
            native.assert_not_called()
        self.assertEqual(list(out.iterdir()), [])
        self.assertEqual(len(list(moved.iterdir())), 1)

    def test_same_bytes_input_replacements_before_writer(self):
        actual = cli.r.retain_verified_compact_v3
        for path in (self.fixture.asset, self.fixture.exe, self.fixture.cfg, self.capture, self.profile):
            with self.subTest(path=path.name):
                p = self.preview()
                moved = path.with_name(path.name + ".old")

                def swap(req, raw, *, path=path, moved=moved, **kwargs):
                    path.rename(moved)
                    path.write_bytes(moved.read_bytes())
                    path.chmod(moved.stat().st_mode & 0o777)
                    return actual(req, raw, **kwargs)

                with (
                    patch.object(cli.r, "retain_verified_compact_v3", side_effect=swap),
                    patch.object(cli.r, "_native_replay") as native,
                ):
                    result, row = self.invoke("--apply", p["plan_sha256"])
                    self.assertEqual(result.exit_code, 1)
                    self.assertEqual(row["status"], "held")
                    native.assert_not_called()
                self.assertEqual(list((self.dest / cli.r.DIRECTORY).iterdir()), [])
                path.unlink()
                moved.rename(path)
        self.assertFalse((self.expert / "corpus").exists())

    def test_same_bytes_library_replacement_before_writer(self):
        actual = cli.r.retain_verified_compact_v3
        p = self.preview()
        lib = self.fixture.library
        moved = lib.with_name("moved-library")

        def swap(req, raw, **kw):
            lib.rename(moved)
            shutil.copytree(moved, lib)
            return actual(req, raw, **kw)

        with (
            patch.object(cli.r, "retain_verified_compact_v3", side_effect=swap),
            patch.object(cli.r, "_native_replay") as native,
        ):
            result, row = self.invoke("--apply", p["plan_sha256"])
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["status"], "held")
            native.assert_not_called()
        self.assertEqual(list((self.dest / cli.r.DIRECTORY).iterdir()), [])

    def test_subprocess_error_is_sanitized(self):
        p = self.preview()
        with patch.object(cli.r, "_native_replay", side_effect=subprocess.TimeoutExpired(["private-command"], 1)):
            result, row = self.invoke("--apply", p["plan_sha256"])
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(row["reason"], "native_subprocess_failed")
        self.assertNotIn("private-command", result.output)
        self.assertEqual(list((self.dest / cli.r.DIRECTORY).iterdir()), [])

    def test_untrusted_writable_ancestor_guidance(self):
        self.experts.chmod(0o775)
        try:
            with patch.object(cli.r, "_native_replay") as native:
                result, row = self.invoke()
                self.assertEqual(result.exit_code, 1)
                self.assertEqual(row["reason"], "untrusted_writable_ancestor")
                self.assertIn("protected owner-controlled path", row["guidance"])
                native.assert_not_called()
            self.assertFalse(self.dest.exists())
            self.assertEqual(self.experts.stat().st_mode & 0o777, 0o775)
        finally:
            self.experts.chmod(0o700)

    def test_existing_wrong_expert_and_legacy_command_untouched(self):
        self.profile.write_text(
            json.dumps({"name": "Another Expert", "vector_store_id": "local", "schema_version": 5}), encoding="utf-8"
        )
        with patch.object(cli.r, "_native_replay") as native:
            result, row = self.invoke()
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(row["reason"], "expert_not_found")
            native.assert_not_called()
        self.assertFalse(self.dest.exists())
        self.assertEqual(cli.expert_retain_nemalo_v3.name, "retain-nemalo-v3")


if __name__ == "__main__":
    unittest.main()
