"""Tests of inspect_build.py on damaged files. Run: python3 -m unittest test_inspect_build (from this folder)."""
import json
import os
import plistlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspect_build.py")


def part(number, value):
    """One field of a protobuf message; only for values under 128 bytes, or 16 KB in two bytes."""
    size = len(value)
    head = bytes([size]) if size < 128 else bytes([size & 0x7F | 0x80, size >> 7])
    return bytes([number << 3 | 2]) + head + value


def element(name, attributes=(), children=()):
    body = part(3, name.encode())
    for key, value in attributes:
        body += part(4, part(2, key.encode()) + part(3, value.encode()))
    for child in children:
        body += part(5, child)
    return part(1, body)


BUNDLE = element("manifest", [("package", "org.example.app"), ("versionCode", "7")], [
    element("uses-permission", [("name", "android.permission.CAMERA")]),
    element("application", [("allowBackup", "false")]),
])


def library(alignment):
    data = bytearray(64 + 56)
    data[:5] = b"\x7fELF\x02"
    struct.pack_into("<Q", data, 32, 64)
    struct.pack_into("<HH", data, 54, 56, 1)
    struct.pack_into("<I", data, 64, 1)
    struct.pack_into("<Q", data, 64 + 48, alignment)
    return bytes(data)


class Inspect(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def run_on(self, name, content):
        path = os.path.join(self.folder.name, name)
        if isinstance(content, bytes):
            with open(path, "wb") as file:
                file.write(content)
        else:
            with zipfile.ZipFile(path, "w") as archive:
                for inside, data in content.items():
                    archive.writestr(inside, data)
        return subprocess.run([sys.executable, "-I", SCRIPT, path], capture_output=True, text=True)

    def refused(self, name, content):
        result = self.run_on(name, content)
        self.assertNotEqual(result.returncode, 0, name)
        self.assertEqual(result.stdout, "", "no facts from a file that was not read whole")
        self.assertIn("as unknown", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def facts(self, name, content):
        result = self.run_on(name, content)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_a_file_that_is_no_zip(self):
        for name in ("a.apk", "a.aab", "a.ipa"):
            self.refused(name, b"")
            self.refused(name, b"not a zip")

    def test_a_zip_of_something_else(self):
        for name in ("a.apk", "a.aab", "a.ipa"):
            self.refused(name, {"a.txt": "x"})

    def test_a_damaged_manifest_never_reads_as_no_permissions(self):
        for data in (b"", bytes(4000), b"<manifest/>", b"\x03\x00\x08\x00", b"\xff" * 400):
            self.refused("a.apk", {"AndroidManifest.xml": data})
            self.refused("a.aab", {"base/manifest/AndroidManifest.xml": data})

    def test_a_bundle_manifest_cut_anywhere(self):
        for size in range(len(BUNDLE)):
            self.refused("a.aab", {"base/manifest/AndroidManifest.xml": BUNDLE[:size]})

    def test_a_whole_bundle_with_good_and_bad_libraries(self):
        facts = self.facts("A Copy.AAB", {
            "base/manifest/AndroidManifest.xml": BUNDLE,
            "base/lib/arm64-v8a/good.so": library(0x4000), "base/lib/arm64-v8a/old.so": library(0x1000),
            "base/lib/arm64-v8a/cut.so": b"\x7fELF\x02\x01", "base/lib/arm64-v8a/none.so": b"",
        })
        self.assertEqual(facts["permissions"], ["android.permission.CAMERA"])
        pages = {name.split("/")[-1]: value for name, value in facts["nativeLibraries"].items()}
        self.assertEqual(pages["good.so"], "16 KB")
        self.assertEqual(pages["old.so"], "NOT 16 KB (4096)")
        self.assertIn("unreadable", pages["cut.so"])
        self.assertIn("unreadable", pages["none.so"])

    def test_the_permissions_of_another_module_count(self):
        other = element("manifest", [], [element("uses-permission", [("name", "android.permission.RECORD_AUDIO")])])
        facts = self.facts("a.aab", {"base/manifest/AndroidManifest.xml": BUNDLE,
                                     "talk/manifest/AndroidManifest.xml": other})
        self.assertIn("android.permission.RECORD_AUDIO", facts["permissions"])

    def test_a_damaged_info_plist(self):
        for data in (b"", b"<plist><dict><key>a", b"bplist00garbage", plistlib.dumps([]), plistlib.dumps({})):
            self.refused("a.ipa", {"Payload/A.app/Info.plist": data})

    def test_a_damaged_privacy_manifest_does_not_hide_the_rest(self):
        info = plistlib.dumps({"CFBundleIdentifier": "org.example.app", "NSCameraUsageDescription": " "})
        facts = self.facts("a.ipa", {"Payload/A.app/Info.plist": info, "Payload/A.app/PrivacyInfo.xcprivacy": b"x",
                                     "Payload/A.app/embedded.mobileprovision": b"<?xml x</plist>"})
        self.assertEqual(facts["emptyPurposeTexts"], ["NSCameraUsageDescription"])
        self.assertIn("unreadable", facts["privacyManifests"]["Payload/A.app/PrivacyInfo.xcprivacy"])
        self.assertEqual(facts["provisioningProfile"], "unreadable")


if __name__ == "__main__":
    unittest.main()
