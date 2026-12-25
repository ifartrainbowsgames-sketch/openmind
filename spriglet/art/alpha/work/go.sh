cd C:/Users/ezraw/openmind/spriglet/art/tools; export PYTHONDONTWRITEBYTECODE=1
time ( python ../alpha/work/fitcheck.py | cut -c1-60 & timeout 60 python alpha_textures.py young sparkle & timeout 60 python alpha_export.py | tail -3|cut -c1-150 & wait )
timeout 90 bash ../alpha/work/run_check.sh "$@"
