#!/usr/bin/env python3
"""
Build a preview app that lists every generated SwiftUI screen, then screenshot each one.

Needs macOS with Xcode. `--dry-run` only writes the gallery source, so it works anywhere.
Screens that do not compile are left out and listed in the report.
"""
import glob, json, os, plistlib, re, subprocess, sys, time

ROOT, OUT, APP = "ios-test", "preview-out", "GangerPreview"
BUNDLE_ID = "io.ganger.preview"


def run(*cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def find_screens():
    screens = {}
    for path in sorted(glob.glob(f"{ROOT}/**/Views/*.swift", recursive=True)):
        m = re.search(r"\bstruct\s+(\w+)\s*:\s*View\b", open(path, encoding="utf-8").read())
        if m:
            screens.setdefault(m.group(1), path)
    return screens


def gallery(names):
    cases = "\n".join(f'    case "{n}": {n}()' for n in names)
    listed = ", ".join(f'"{n}"' for n in names)
    return f'''import SwiftUI

let screenNames: [String] = [{listed}]

@ViewBuilder func screen(_ name: String) -> some View {{
    switch name {{
{cases}
    default: Text("Unknown screen")
    }}
}}

struct Selection: Identifiable {{ let id: String }}

struct Gallery: View {{
    @State private var selected: Selection?
    var body: some View {{
        NavigationStack {{
            List(screenNames, id: \\.self) {{ name in
                Button(name) {{ selected = Selection(id: name) }}
            }}
            .navigationTitle("Generated screens")
        }}
        .sheet(item: $selected) {{ item in
            VStack(spacing: 0) {{
                Button("Close") {{ selected = nil }}.padding(10)
                screen(item.id)
            }}
        }}
    }}
}}

@main struct {APP}App: App {{
    var body: some Scene {{
        WindowGroup {{
            let args = ProcessInfo.processInfo.arguments
            if let i = args.firstIndex(of: "--screen"), i + 1 < args.count {{
                screen(args[i + 1])
            }} else {{
                Gallery()
            }}
        }}
    }}
}}
'''


def main():
    os.makedirs(OUT, exist_ok=True)
    screens = find_screens()
    if not screens:
        sys.exit(f"No SwiftUI screens found under {ROOT}/")
    source = f"{OUT}/Gallery.swift"
    if "--dry-run" in sys.argv:
        open(source, "w").write(gallery(list(screens)))
        print(f"Wrote {source} with {len(screens)} screens")
        return

    sdk = run("xcrun", "--sdk", "iphonesimulator", "--show-sdk-path").stdout.strip()
    shared = glob.glob(f"{ROOT}/**/Resources/ColorPalette.swift", recursive=True)[:1]
    base = ["xcrun", "--sdk", "iphonesimulator", "swiftc", "-sdk", sdk, "-swift-version", "5", "-parse-as-library"]

    good, failed = {}, {}
    for name, path in screens.items():
        r = run(*base, "-target", "arm64-apple-ios17.0-simulator", "-typecheck", path, *shared, check=False)
        if r.returncode == 0:
            good[name] = path
        else:
            failed[name] = r.stderr
    report = [f"## {len(good)} of {len(screens)} generated screens compile"]
    report += [f"- ✅ {n}" for n in good] + [f"- ❌ {n}" for n in failed]
    for name, err in failed.items():
        report += [f"\n### {name}", "```", err[:2000], "```"]
    open(f"{OUT}/report.md", "w").write("\n".join(report))
    if not good:
        sys.exit("No screen compiled. See report.md.")

    open(source, "w").write(gallery(list(good)))
    bundle = f"{OUT}/{APP}.app"
    os.makedirs(bundle, exist_ok=True)
    slices = []
    for arch in ("arm64", "x86_64"):  # both, so the build runs on either kind of simulator
        binary = f"{OUT}/{APP}-{arch}"
        r = run(*base, "-target", f"{arch}-apple-ios17.0-simulator", "-module-name", APP,
                source, *good.values(), *shared, "-o", binary, check=False)
        if r.returncode:
            sys.exit(r.stderr)
        slices.append(binary)
    run("lipo", "-create", *slices, "-output", f"{bundle}/{APP}")
    with open(f"{bundle}/Info.plist", "wb") as f:
        plistlib.dump({
            "CFBundleIdentifier": BUNDLE_ID, "CFBundleExecutable": APP, "CFBundleName": APP,
            "CFBundlePackageType": "APPL", "CFBundleVersion": "1", "CFBundleShortVersionString": "1.0",
            "CFBundleSupportedPlatforms": ["iPhoneSimulator"], "MinimumOSVersion": "17.0",
            "UIDeviceFamily": [1], "UILaunchScreen": {},
        }, f)
    run("codesign", "--force", "--sign", "-", bundle)
    run("ditto", "-c", "-k", "--keepParent", bundle, f"{OUT}/{APP}.zip")

    devices = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j").stdout)["devices"]
    udid = next(d["udid"] for runtime, ds in sorted(devices.items(), reverse=True) if "iOS" in runtime
                for d in ds if d["name"].startswith("iPhone"))
    run("xcrun", "simctl", "bootstatus", udid, "-b")
    run("xcrun", "simctl", "install", udid, bundle)
    os.makedirs(f"{OUT}/screenshots", exist_ok=True)
    for name in good:
        run("xcrun", "simctl", "launch", "--terminate-running-process", udid, BUNDLE_ID, "--screen", name)
        time.sleep(4)
        run("xcrun", "simctl", "io", udid, "screenshot", f"{OUT}/screenshots/{name}.png")
    print(report[0])


if __name__ == "__main__":
    main()
