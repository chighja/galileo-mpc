#!/usr/bin/env bash
# Build Galileo: parameters, presets, skin, then the plugin with Akai's MPC Plugin SDK (a checkout, MPC_SDK, default ~/mpc-plugin-builder-sdk).
# Output: $MPC_SDK/plugins/Galileo/build/BIG1990 - VST - Galileo/ (armv7 and aarch64 binaries; the Live III wants aarch64).
set -euo pipefail
cd "$(dirname "$0")"
SDK="${MPC_SDK:-$HOME/mpc-plugin-builder-sdk}"
python3 tools/gen_params.py
python3 tools/gen_plugin_params.py
python3 tools/gen_plugin_presets.py
python3 skin/make_galileo_skin.py plugin/skins
rm -rf "$SDK/plugins/Galileo"
mkdir -p "$SDK/plugins/Galileo"
cp -r plugin/. "$SDK/plugins/Galileo/"
rm -f "$SDK/plugins/Galileo/src/engine_ids.txt" "$SDK/plugins/Galileo/src/extra_defaults.json"
cp -r src/dsp "$SDK/plugins/Galileo/src/kr106"
cp LICENSE UPSTREAM-AUTHORS "$SDK/plugins/Galileo/"
python3 "$SDK/tools/build.py" "$SDK/plugins/Galileo" "$@"
B="$SDK/plugins/Galileo/build/BIG1990 - VST - Galileo"
cp LICENSE UPSTREAM-AUTHORS README.md "$B/"
echo "built: $B"
