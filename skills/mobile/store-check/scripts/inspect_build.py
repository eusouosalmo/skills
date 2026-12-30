#!/usr/bin/env python3
"""Reads an .aab, .apk or .ipa and prints, as JSON, the facts a store reviews.

Needs only Python 3.8 or later. It opens the file as a zip, reads, and writes nothing.
Usage: python3 -I inspect_build.py <file.aab | file.apk | file.ipa>
"""
import json
import os
import plistlib
import re
import struct
import sys
import zipfile

# A name in the code proves only that a library is there, never what it sends.
LIBRARIES = {
    "Google Play Billing": "com/android/billingclient",
    "RevenueCat": "com/revenuecat",
    "Google Mobile Ads": "com/google/android/gms/ads",
    "Google User Messaging Platform (ad consent)": "com/google/android/ump",
    "Unity Ads": "com/unity3d/ads",
    "AppLovin": "com/applovin",
    "ironSource": "com/ironsource",
    "Meta (Facebook) SDK": "com/facebook/appevents",
    "Firebase Analytics": "com/google/firebase/analytics",
    "Firebase Crashlytics": "com/google/firebase/crashlytics",
    "Firebase Cloud Messaging": "com/google/firebase/messaging",
    "Firebase Auth": "com/google/firebase/auth",
    "Google sign-in": "com/google/android/gms/auth",
    "Sentry": "io/sentry",
    "Amplitude": "com/amplitude",
    "Mixpanel": "com/mixpanel",
    "PostHog": "com/posthog",
    "Segment": "com/segment/analytics",
    "AppsFlyer": "com/appsflyer",
    "Adjust": "com/adjust/sdk",
    "OneSignal": "com/onesignal",
    "Play Integrity": "com/google/android/play/core/integrity",
    "Play Age Signals": "com/google/android/play/agesignals",
}
# The attributes this script reads, by resource id: an .apk may drop their names.
ATTRIBUTES = {
    0x01010003: "name", 0x0101000F: "debuggable", 0x01010010: "exported", 0x0101020C: "minSdkVersion",
    0x0101021B: "versionCode", 0x0101021C: "versionName", 0x01010270: "targetSdkVersion",
    0x01010271: "maxSdkVersion", 0x01010280: "allowBackup", 0x010104EC: "usesCleartextTraffic", 0x01010545: "appCategory",
}
PAGE = 0x4000  # 16 KB, the memory page Google Play asks 64-bit libraries to support


def varint(data, at):
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, at
        shift += 7


def fields(data):
    """Every (number, value) of a protobuf message."""
    at = 0
    while at < len(data):
        key, at = varint(data, at)
        kind = key & 7
        if kind == 0:
            value, at = varint(data, at)
        elif kind == 2:
            size, at = varint(data, at)
            value, at = data[at:at + size], at + size
        elif kind in (1, 5):
            size = 8 if kind == 1 else 4
            value, at = data[at:at + size], at + size
        else:
            raise ValueError("the manifest is not in the format of an .aab")
        if at > len(data):
            raise ValueError("the manifest is cut short")
        yield key >> 3, value


def manifest_of_aab(data):
    """The elements of a protobuf manifest (aapt2's XmlNode), in order: (name, attributes)."""
    found = []

    def node(message):
        for number, value in fields(message):
            if number == 1:
                element(value)

    def element(message):
        name, attributes, children = "", {}, []
        for number, value in fields(message):
            if number == 3:
                name = value.decode()
            elif number == 4:
                parts = dict(fields(value))
                attributes[parts.get(2, b"").decode()] = parts.get(3, b"").decode()
            elif number == 5:
                children.append(value)
        found.append((name, attributes))
        for child in children:
            node(child)

    node(data)
    return found


def manifest_of_apk(data):
    """The elements of a compiled Android manifest, in order: (name, attributes)."""
    strings, ids, found = [], [], []
    if data[:4] != b"\x03\x00\x08\x00":
        raise ValueError("the manifest is not in the format of an .apk")
    at = 8
    while at < len(data):
        kind, header, size = struct.unpack_from("<HHI", data, at)
        if size < 8 or at + size > len(data):
            raise ValueError("the manifest is cut short")
        if kind == 0x0001:
            count, _, flags, start, _ = struct.unpack_from("<5I", data, at + 8)
            for i in range(count):
                place = at + start + struct.unpack_from("<I", data, at + header + 4 * i)[0]
                if flags & 0x100:
                    place += 2 if data[place] & 0x80 else 1
                    length, place = data[place], place + 1
                    if length & 0x80:
                        length, place = (length & 0x7F) << 8 | data[place], place + 1
                    strings.append(data[place:place + length].decode("utf-8", "replace"))
                else:
                    length, place = struct.unpack_from("<H", data, place)[0], place + 2
                    if length & 0x8000:
                        length = (length & 0x7FFF) << 16 | struct.unpack_from("<H", data, place)[0]
                        place += 2
                    strings.append(data[place:place + 2 * length].decode("utf-16-le", "replace"))
        elif kind == 0x0180:
            ids = struct.unpack_from("<%dI" % ((size - header) // 4), data, at + header)
        elif kind == 0x0102:
            _, name, start, each, count = struct.unpack_from("<IIHHH", data, at + header)
            attributes = {}
            for i in range(count):
                place = at + header + start + each * i
                _, key, raw, _, _, sort, value = struct.unpack_from("<IIIHBBI", data, place)
                known = ATTRIBUTES.get(ids[key]) if key < len(ids) else None
                if sort == 0x03:
                    value = strings[value]
                elif sort == 0x12:
                    value = "true" if value else "false"
                elif raw != 0xFFFFFFFF:
                    value = strings[raw]
                attributes[known or strings[key]] = str(value)
            found.append((strings[name], attributes))
        at += size
    return found


def pages_of(library):
    """What the alignment of a native library says about pages of 16 KB."""
    if library[:4] != b"\x7fELF" or len(library) < 5:
        return "unreadable: not a native library"
    if library[4] != 2:
        return "32-bit"
    try:
        table = struct.unpack_from("<Q", library, 32)[0]
        each, count = struct.unpack_from("<HH", library, 54)
        sizes = [struct.unpack_from("<Q", library, table + each * i + 48)[0]
                 for i in range(count) if struct.unpack_from("<I", library, table + each * i)[0] == 1]
    except struct.error:
        return "unreadable: cut short"
    if not sizes:
        return "unreadable: no loadable part"
    return "16 KB" if min(sizes) >= PAGE else "NOT 16 KB (%d)" % min(sizes)


def named_debug(names):
    """Files of a debug build often say so in their name; none proves nothing."""
    return [name for name in names if re.search(r"(?<![a-z])debug(?!symbols|_?info|probeskt)", name.lower()) and not name.endswith("/")]


def plist(data):
    """A property list whose root is a dictionary; ValueError for anything else."""
    try:
        content = plistlib.loads(data)
    except Exception as error:  # plistlib raises errors of several kinds for a damaged file
        raise ValueError("damaged property list (%s)" % error)
    if not isinstance(content, dict):
        raise ValueError("a property list with no dictionary in it")
    return content


def profile_of(archive, names):
    name = next((n for n in names if n.endswith("embedded.mobileprovision")), None)
    if name is None:
        return "none: signed later, or taken from the store"
    text = re.search(rb"<\?xml.*?</plist>", archive.read(name), re.S)
    if text is None:
        return "unreadable"
    try:
        profile = plist(text.group(0))
    except ValueError:
        return "unreadable"
    if profile.get("Entitlements", {}).get("get-task-allow"):
        return "development"
    if profile.get("ProvisionedDevices"):
        return "ad hoc (chosen devices)"
    return "enterprise" if profile.get("ProvisionsAllDevices") else "App Store"


def android(archive, is_bundle):
    names = archive.namelist()
    path = "base/manifest/AndroidManifest.xml" if is_bundle else "AndroidManifest.xml"
    elements = (manifest_of_aab if is_bundle else manifest_of_apk)(archive.read(path))
    if is_bundle:  # what the other modules ask for counts too
        for name in names:
            if re.fullmatch(r"[^/]+/manifest/AndroidManifest\.xml", name) and name != path:
                elements += manifest_of_aab(archive.read(name))

    def first(wanted):
        return next((attributes for name, attributes in elements if name == wanted), {})

    libraries = {}
    for name in names:
        if name.endswith(".so"):
            libraries[name] = pages_of(archive.read(name))
    code = [archive.read(name) for name in names if name.endswith(".dex")]
    folders = {re.search(r"lib/([^/]+)/", name).group(1) for name in libraries if re.search(r"lib/([^/]+)/", name)}
    application, sdk, root = first("application"), first("uses-sdk"), first("manifest")
    if not root.get("package") or not any(name == "application" for name, _ in elements):
        raise ValueError("the manifest has no package or no application, so nothing in it can be trusted")
    return {
        "package": root.get("package"),
        "versionCode": root.get("versionCode"),
        "versionName": root.get("versionName"),
        "minSdkVersion": sdk.get("minSdkVersion"),
        "targetSdkVersion": sdk.get("targetSdkVersion"),
        "permissions": sorted({a.get("name", "?") for n, a in elements if n.startswith("uses-permission")}),
        "debuggable": application.get("debuggable", "not set (false)"),
        "allowBackup": application.get("allowBackup", "not set (true)"),
        "usesCleartextTraffic": application.get("usesCleartextTraffic", "not set"),
        "exportedComponents": [a.get("name") for _, a in elements if a.get("exported") == "true"],
        "foregroundOrOtherServices": [a.get("name") for n, a in elements if n == "service"],
        "signed": any(re.match(r"META-INF/.*\.(RSA|DSA|EC)$", name) for name in names)
        or ("a newer signature may exist: check with apksigner" if not is_bundle else False),
        "nativeLibraries": libraries,
        "processors": sorted(folders),
        "missing64Bit": bool(folders) and not folders & {"arm64-v8a", "x86_64"},
        "isGame": application.get("appCategory") in ("0", "game") or application.get("isGame") == "true",
        "filesNamedDebug": named_debug(names),
        "knownServicesInTheCode (an empty list proves nothing)": sorted(label for label, mark in LIBRARIES.items()
                                          if any(mark.encode() in dex for dex in code)),
        "nativeDebugSymbols": any("debugsymbols" in name for name in names),
    }


def ios(archive):
    names = archive.namelist()
    root = next((name for name in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", name)), None)
    if root is None:
        raise ValueError("no Payload/<name>.app/Info.plist in this .ipa")
    info = plist(archive.read(root))
    if not info.get("CFBundleIdentifier"):
        raise ValueError("Info.plist has no bundle identifier, so nothing in it can be trusted")
    purposes = {key: value for key, value in info.items() if key.endswith("UsageDescription")}
    manifests = {}
    for name in names:
        if name.endswith(".xcprivacy"):
            try:
                content = plist(archive.read(name))
            except ValueError as error:
                manifests[name] = "unreadable: %s" % error
                continue
            manifests[name] = {
                "tracking": content.get("NSPrivacyTracking"),
                "collected": [item.get("NSPrivacyCollectedDataType") for item in content.get("NSPrivacyCollectedDataTypes", [])],
                "reasons": {item.get("NSPrivacyAccessedAPIType"): item.get("NSPrivacyAccessedAPITypeReasons")
                            for item in content.get("NSPrivacyAccessedAPITypes", [])},
            }
    return {
        "bundleId": info.get("CFBundleIdentifier"),
        "version": info.get("CFBundleShortVersionString"),
        "build": info.get("CFBundleVersion"),
        "minimumOS": info.get("MinimumOSVersion"),
        "builtWithSDK": info.get("DTSDKName"),
        "builtWithXcode": info.get("DTXcode"),
        "devices": {1: "iPhone", 2: "iPad"}.get(info["UIDeviceFamily"][0]) if len(info.get("UIDeviceFamily", [])) == 1
        else "iPhone and iPad" if info.get("UIDeviceFamily") else None,
        "encryptionAnswer": info.get("ITSAppUsesNonExemptEncryption", "not set: App Store Connect asks at each upload"),
        "purposeTexts": purposes,
        "emptyPurposeTexts": sorted(key for key, value in purposes.items() if not str(value).strip()),
        "transportSecurity": info.get("NSAppTransportSecurity", "default"),
        "privacyManifests": manifests or "none in the app",
        "frameworks": sorted({m.group(1) for name in names for m in [re.search(r"/Frameworks/([^/]+)\.(?:framework|dylib)", name)] if m}),
        "filesNamedDebug": named_debug(names),
        "provisioningProfile": profile_of(archive, names),
    }


def main():
    if len(sys.argv) != 2 or not sys.argv[1].lower().endswith((".aab", ".apk", ".ipa")):
        sys.exit(__doc__)
    path = sys.argv[1]
    try:
        with zipfile.ZipFile(path) as archive:
            facts = ios(archive) if path.lower().endswith(".ipa") else android(archive, path.lower().endswith(".aab"))
    except Exception as error:  # a damaged file may fail anywhere: never print half of the facts
        sys.exit("Could not read %s: %s. Mark what it would prove as unknown." % (path, error))
    facts["fileSizeMB"] = round(os.path.getsize(path) / 1e6, 1)
    print(json.dumps(facts, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
