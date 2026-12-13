#!/usr/bin/env bash
# Rebuild everything: textures + street + cars (Blender, from code), the navmesh (Recast via Godot), and the web export.
# Needs: python3 with bpy, Pillow, numpy;  godot 4.8 with web export templates.
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--models" ]; then
  python3 tools/textures.py
  CHUNK=100 OUT_GLB="$PWD/game/assets/tokyo_street.glb" python3 tools/build_tokyo.py
  python3 tools/build_cars.py game/assets
  cp public_layout_tmp.json game/assets/tokyo_layout.json 2>/dev/null || true
fi
godot --headless --path game --import
godot --headless --path game -- --bake-nav
godot --headless --path game --export-release "Web" ../server/public/index.html
echo "built: server/public  (run: cd server && npm install && npm start)"
