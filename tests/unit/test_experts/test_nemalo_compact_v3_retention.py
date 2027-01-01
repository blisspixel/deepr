"""Synthetic native-boundary transaction controls; no real Nemalo or model invocation.

The private subprocess function is mocked ONLY in these tests. All file and
publication checks operate on newly created disposable fixture paths.
"""

import base64
import copy
import errno
import hashlib
import json
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from deepr.experts import nemalo_compact_v3_retention as r
from deepr.experts.nemalo_compact_v3 import CompactV3Error, parse_compact_v3_specimen

from .test_nemalo_compact_v3 import dump, fixture


def digest(b):
    return hashlib.sha256(b).hexdigest()


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.expert = self.base / "expert"
        self.out = self.expert / r.DIRECTORY
        self.library = self.base / "library"
        for p in (self.expert, self.out, self.library):
            p.mkdir(mode=0o700)
        self.exe = self.base / "fake-native"
        self.exe.write_bytes(b"\x7fELF not an executable, synthetic only")
        self.exe.chmod(0o700)
        self.cfg = self.base / "config.json"
        self.cfg.write_bytes(b'{"schema_version":1,"network":false}\n')
        self.cfg.chmod(0o600)
        content = b"%PDF synthetic bytes; never parsed or executed by native"
        self.sha = digest(content)
        rel = f"assets/sha256/{self.sha[:2]}/{self.sha}.pdf"
        self.asset = self.library / rel
        for directory in (self.library / "assets", self.library / "assets" / "sha256", self.asset.parent):
            directory.mkdir(mode=0o700)
        self.asset.write_bytes(content)
        self.asset.chmod(0o600)
        f = fixture()
        d = f["data"]
        e = d["evidence"]
        d["asset_id"] = "sha256:" + self.sha
        d["library"] = str(self.library)
        d["source_path"] = rel
        e["metadata"]["asset_id"] = d["asset_id"]
        e["metadata"]["recorded_bytes"] = len(content)
        d["locator"]["asset_id"] = d["asset_id"]
        e["locator"]["asset_id"] = d["asset_id"]
        encoded = e["reference"].split(":", 1)[1]
        token = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
        token["asset_id"] = d["asset_id"]
        e["reference"] = "nemaloevidence3:" + base64.urlsafe_b64encode(dump(token)).decode().rstrip("=")
        self.raw = dump(f)
        self.f = f
        p = parse_compact_v3_specimen(self.raw)
        self.req = r.RetentionRequest(
            expert_name="synthetic-expert",
            expert_root=str(self.expert),
            authorization_id="synthetic-test-scope",
            executable=str(self.exe),
            executable_sha256=digest(self.exe.read_bytes()),
            managed_library=str(self.library),
            config_file=str(self.cfg),
            config_sha256=digest(self.cfg.read_bytes()),
            asset_id=p.asset_id,
            asset_bytes=len(content),
            asset_relative_path=rel,
            library_id=p.library_id,
            holding_sha256=p.holding_sha256,
            reference=p.reference,
            selection=p.selection,
        )

    def _retain(self):
        return r.retain_verified_compact_v3(self.req, self.raw)

    def _assert_empty(self):
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertFalse((self.expert / "corpus").exists())

    def test_success_private_exact_and_repeat(self):
        with patch.object(r, "_native_replay", return_value=self.raw) as native:
            a = self._retain()
            b = self._retain()
        self.assertEqual(native.call_count, 2)  # actual service always replays, here mocked
        self.assertTrue(a.created)
        self.assertFalse(b.created)
        self.assertEqual(a.record_id, b.record_id)
        self.assertEqual(a.record_sha256, b.record_sha256)
        self.assertFalse(a.corpus_indexed)
        self.assertFalse((self.expert / "corpus").exists())
        path = self.out / a.record_name
        row = json.loads(path.read_bytes())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.stat().st_nlink, 1)
        self.assertEqual(digest(path.read_bytes()), a.record_sha256)
        body = row["evidence"]
        self.assertEqual(base64.b64decode(body["quotation_utf8_base64"]), self.f["data"]["text"].encode())
        self.assertEqual(body["metadata_byte_status"], "not_revalidated")
        self.assertTrue(body["selected_bytes_replayed"])  # synthetic test observation only
        self.assertFalse(body["corpus_indexed"])
        self.assertNotIn(str(self.base), path.read_text())
        self.assertEqual(len(list(self.out.iterdir())), 1)

    def test_failed_authority_and_identity_refuse_before_native(self):
        requests = [
            replace(self.req, executable_sha256="0" * 64),
            replace(self.req, asset_bytes=self.req.asset_bytes + 1),
            replace(self.req, reference="invalid"),
            replace(self.req, authorization_id=""),
            replace(self.req, asset_relative_path="../escape.pdf"),
            replace(self.req, expert_root=str(self.library)),
            replace(self.req, config_sha256="a" * 64),
        ]
        for req in requests:
            with self.subTest(req=req), patch.object(r, "_native_replay") as native:
                with self.assertRaises((r.NativeRetentionError, CompactV3Error, OSError)):
                    r.retain_verified_compact_v3(req, self.raw)
                native.assert_not_called()
                self._assert_empty()

    def test_native_missing_pipe_cleanup_and_sanitized_timeout(self):
        for missing in ("stdout", "stderr", "both"):
            for timed_out in (False, True):
                with self.subTest(missing=missing, timed_out=timed_out):
                    stdout = None if missing in ("stdout", "both") else Mock()
                    stderr = None if missing in ("stderr", "both") else Mock()
                    wait = (
                        Mock(side_effect=subprocess.TimeoutExpired(["private"], 1))
                        if timed_out
                        else Mock(return_value=-9)
                    )
                    proc = SimpleNamespace(stdout=stdout, stderr=stderr, returncode=None, pid=12345, wait=wait)
                    with (
                        patch.object(r, "_no_file_caps"),
                        patch.object(r.subprocess, "Popen", return_value=proc),
                        patch.object(r.os, "killpg") as kill,
                        patch.object(r.time, "sleep"),
                        self.assertRaisesRegex(
                            r.NativeRetentionError,
                            "native_cleanup_timeout" if timed_out else "native_pipe_setup_failed",
                        ),
                    ):
                        r._native_replay(("synthetic",), 0, time.monotonic() + 1)
                    self.assertEqual(kill.call_args_list, [call(12345, 15), call(12345, 9)])
                    wait.assert_called_once_with(timeout=1)
                    for pipe in (stdout, stderr):
                        if pipe is not None:
                            pipe.close.assert_called_once_with()

    def test_native_failures_and_wrong_result_write_nothing(self):
        for side in (r.NativeRetentionError("timeout"), r.NativeRetentionError("child_failed")):
            with patch.object(r, "_native_replay", side_effect=side):
                with self.assertRaises(r.NativeRetentionError):
                    self._retain()
                self._assert_empty()
        for mutate in ("status", "source_path", "quote", "selection"):
            f = copy.deepcopy(self.f)
            d = f["data"]
            e = d["evidence"]
            if mutate == "status":
                f["status"] = "error"
            elif mutate == "source_path":
                d["source_path"] = "wrong.pdf"
            elif mutate == "quote":
                d["text"] = e["quotation"] = "wrong"
            else:
                e["selection"]["max_bytes"] = 8192
            with patch.object(r, "_native_replay", return_value=dump(f)):
                with self.assertRaises((r.NativeRetentionError, CompactV3Error)):
                    self._retain()
                self._assert_empty()

    def test_local_drift_during_replay_write_nothing(self):
        old = self.asset.read_bytes()

        def changed(*args):
            self.asset.write_bytes(b"x" * len(old))
            return self.raw

        with patch.object(r, "_native_replay", side_effect=changed):
            with self.assertRaises(r.NativeRetentionError):
                self._retain()
        self._assert_empty()

    def test_symlink_asset_or_output_refused(self):
        hidden = self.base / "other.pdf"
        self.asset.rename(hidden)
        self.asset.symlink_to(hidden)
        with patch.object(r, "_native_replay") as native:
            with self.assertRaises((OSError, r.NativeRetentionError)):
                self._retain()
            native.assert_not_called()
        self._assert_empty()
        self.asset.unlink()
        hidden.rename(self.asset)
        renamed = self.expert / "outside"
        self.out.rename(renamed)
        self.out.symlink_to(renamed)
        with patch.object(r, "_native_replay") as native:
            with self.assertRaises((OSError, r.NativeRetentionError)):
                self._retain()
            native.assert_not_called()
        self.assertEqual(list(renamed.iterdir()), [])
        self.assertFalse((self.expert / "corpus").exists())

    def test_conflict_and_observation_tamper_no_replacement(self):
        with patch.object(r, "_native_replay", return_value=self.raw):
            a = self._retain()
            path = self.out / a.record_name
            row = json.loads(path.read_bytes())
            row["observed_at"] = "2000-01-01T00:00:00+00:00"
            bad = r._stable(row) + b"\n"
            path.write_bytes(bad)
            with self.assertRaises(r.NativeRetentionError):
                self._retain()
            self.assertEqual(path.read_bytes(), bad)
            self.assertEqual(len(list(self.out.iterdir())), 1)

    def test_crash_before_or_after_no_replace(self):
        real = r._publish_new
        with (
            patch.object(r, "_native_replay", return_value=self.raw),
            patch.object(r, "_publish_new", side_effect=OSError("before_publish")),
        ):
            with self.assertRaises(OSError):
                self._retain()
        self._assert_empty()

        def after(*args, **kw):
            real(*args, **kw)
            raise OSError("durability_return_failed")

        with (
            patch.object(r, "_native_replay", return_value=self.raw),
            patch.object(r, "_publish_new", side_effect=after),
        ):
            with self.assertRaises(OSError):
                self._retain()
        prior = list(self.out.iterdir())
        self.assertEqual(len(prior), 1)
        old = prior[0].read_bytes()
        with patch.object(r, "_native_replay", return_value=self.raw):
            b = self._retain()
        self.assertFalse(b.created)
        self.assertEqual(prior[0].read_bytes(), old)

    def test_directory_replacement_before_open_and_during_link(self):
        for phase in ("open", "link"):
            with self.subTest(phase=phase):
                hidden = self.expert / "moved"
                real = getattr(r.os, phase)
                switched = [False]

                def switch(*args, real=real, hidden=hidden, switched=switched, **kw):
                    is_temp = isinstance(args[0], str) and args[0].startswith(".pending-")
                    if is_temp and not switched[0]:
                        switched[0] = True
                        self.out.rename(hidden)
                        self.out.mkdir(mode=0o700)
                    return real(*args, **kw)

                with (
                    patch.object(r, "_native_replay", return_value=self.raw),
                    patch.object(r.os, phase, side_effect=switch),
                ):
                    with self.assertRaises((r.NativeRetentionError, OSError)):
                        self._retain()
                self.assertTrue(switched[0])
                self.assertEqual(list(self.out.iterdir()), [])  # replacement never touched
                old = list(hidden.iterdir())
                self.assertEqual(len(old), int(phase == "link"))
                for path in old:
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                    self.assertFalse(path.name.startswith(".pending-"))
                    path.unlink()
                self.out.rmdir()
                hidden.rename(self.out)

    def test_file_capability_fail_closed(self):
        for side in (b"", b"cap", OSError(errno.EOPNOTSUPP, "unsupported"), OSError(errno.EPERM, "denied")):
            kw = {"side_effect": side} if isinstance(side, Exception) else {"return_value": side}
            with patch.object(r.os, "getxattr", **kw), patch.object(r, "_native_replay") as native:
                with self.assertRaises(r.NativeRetentionError):
                    self._retain()
                native.assert_not_called()
                self._assert_empty()
        with (
            patch.object(r.os, "getxattr", side_effect=OSError(errno.ENODATA, "absent")),
            patch.object(r, "_native_replay", return_value=self.raw),
        ):
            self.assertTrue(self._retain().created)

    def test_concurrent_same_identity_no_overwrite(self):
        with patch.object(r, "_native_replay", return_value=self.raw):
            with ThreadPoolExecutor(max_workers=2) as p:
                a, b = list(p.map(lambda _: self._retain(), range(2)))
        self.assertEqual(a.record_id, b.record_id)
        self.assertEqual(a.record_sha256, b.record_sha256)
        self.assertEqual(sum((a.created, b.created)), 1)
        self.assertEqual(len(list(self.out.iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
