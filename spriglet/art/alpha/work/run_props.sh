# usage: run_check.sh row row ...   at most four Blender processes at once
cd C:/Users/ezraw/openmind/spriglet/art
export PYTHONDONTWRITEBYTECODE=1
for r in "$@"; do
  "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --factory-startup --python-exit-code 1 --python tools/alpha_props_check.py -- C:/Users/ezraw/openmind/spriglet/art/alpha/work C:/Users/ezraw/openmind/spriglet/art/alpha/work $r 2>&1 | grep -E "Error|File \"|rendered" &
  while [ $(jobs -r | wc -l) -ge 4 ]; do sleep 0.2; done
done; wait
