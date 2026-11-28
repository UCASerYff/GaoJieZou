#!/bin/zsh
set -euo pipefail
ROOT=${0:A:h:h}
python3 "$ROOT/scripts/require_build_lease.py"
build_variant=()
if [[ "${1:-}" == --verify-unsigned ]]; then
    [[ $# == 1 ]] || { echo 'Expected only --verify-unsigned'; exit 2; }
    build_variant=(--verify-unsigned)
    export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
    BUILD="$ROOT/build.verify.noindex"
else
    export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
    BUILD="$ROOT/build.noindex"
fi
APP="$BUILD/搞节奏.app"
SIGNING_IDENTITY=${GAO_SIGNING_IDENTITY:-A15B2B2D22B018CBC842063C9A8A589946647524}
[[ -d "$DEVELOPER_DIR" ]] || { echo '需要完整 Xcode';exit 1; }
mkdir -p "$BUILD/cache" "$BUILD/icon.iconset"
if [[ "${1:-}" != "--skip-frameworks" ]]; then
    "$ROOT/scripts/build_framework.sh" "${build_variant[@]}" > "$BUILD/framework-build.log" 2>&1 || { tail -60 "$BUILD/framework-build.log";exit 1;}
    "$ROOT/scripts/build_widgets.sh" "${build_variant[@]}" > "$BUILD/widget-build.log" 2>&1 || { tail -60 "$BUILD/widget-build.log";exit 1;}
fi
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$APP/Contents/Frameworks" "$APP/Contents/PlugIns"
for size in 16 32 128 256 512; do
    sips -z $size $size "$ROOT/Resources/GaoJieZouIcon.png" --out "$BUILD/icon.iconset/icon_${size}x${size}.png" >/dev/null
    double=$((size*2))
    sips -z $double $double "$ROOT/Resources/GaoJieZouIcon.png" --out "$BUILD/icon.iconset/icon_${size}x${size}@2x.png" >/dev/null
done
python3 "$ROOT/scripts/pack_icon.py" "$BUILD/icon.iconset" "$APP/Contents/Resources/GaoJieZou.icns"
SDK=$(xcrun --sdk macosx --show-sdk-path)
MACROS="$DEVELOPER_DIR/Platforms/MacOSX.platform/Developer/usr/lib/swift/host/plugins/libSwiftUIMacros.dylib"
HOST_SOURCES=(
    "$ROOT/Host/AppMain.swift"
    "$ROOT/Host/AppLifecycleLog.swift"
    "$ROOT/Host/FocusStatusPresentation.swift"
    "$ROOT/Host/ResidentAppController.swift"
    "$ROOT/Host/Settings.swift"
)
swiftc -swift-version 5 -parse-as-library -O -sdk "$SDK" -target arm64-apple-macosx14.0 -module-cache-path "$BUILD/cache" -load-plugin-library "$MACROS" -F "$BUILD/Frameworks" -framework Rhythm -framework RhythmHealth -framework AppKit -framework SwiftUI -framework UserNotifications -framework CryptoKit -lsqlite3 -Xlinker -rpath -Xlinker @executable_path/../Frameworks "${HOST_SOURCES[@]}" "$ROOT/Integration/Shared/IntegrationAuthority.swift" -o "$APP/Contents/MacOS/GaoJieZou"
cp "$ROOT/Info.plist" "$APP/Contents/Info.plist"
cp "$ROOT/Resources/GaoJieZouIcon.png" "$APP/Contents/Resources/"
ditto "$BUILD/Frameworks/Rhythm.framework" "$APP/Contents/Frameworks/Rhythm.framework"
ditto "$BUILD/Frameworks/RhythmHealth.framework" "$APP/Contents/Frameworks/RhythmHealth.framework"
ditto "$BUILD/PlugIns/GaoJieZouWidgets.appex" "$APP/Contents/PlugIns/GaoJieZouWidgets.appex"
ditto "$BUILD/PlugIns/RhythmHealthWidgets.appex" "$APP/Contents/PlugIns/RhythmHealthWidgets.appex"
python3 "$ROOT/scripts/check_macos_bundle.py" "$APP" --check-linkage

if [[ "${1:-}" == --verify-unsigned ]]; then
    echo "Built verification bundle: $APP"
    exit 0
fi
codesign --force --sign "$SIGNING_IDENTITY" "$APP/Contents/Frameworks/RhythmHealth.framework"
for helper in "$APP"/Contents/Frameworks/Rhythm.framework/Versions/A/Resources/UsageEngine/tokscale(N); do codesign --force --sign "$SIGNING_IDENTITY" --options runtime "$helper"; done
codesign --force --sign "$SIGNING_IDENTITY" "$APP/Contents/Frameworks/Rhythm.framework"
codesign --force --sign "$SIGNING_IDENTITY" --entitlements "$ROOT/Widget.entitlements" "$APP/Contents/PlugIns/GaoJieZouWidgets.appex"
codesign --force --sign "$SIGNING_IDENTITY" --entitlements "$ROOT/Integrated/Health/Widgets/Widget.entitlements" "$APP/Contents/PlugIns/RhythmHealthWidgets.appex"
codesign --force --sign "$SIGNING_IDENTITY" --entitlements "$ROOT/App.entitlements" "$APP"
codesign --verify --deep --strict "$APP"
echo "Built $APP"
