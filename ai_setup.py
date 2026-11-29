import bpy, time, sys
from pathlib import Path

LOG = Path(r"D:\数据opencode\projects\anyimage-demo\ai_setup.log")
def log(*a):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(" ".join(str(x) for x in a) + "\n")

log("=== start", time.strftime("%H:%M:%S"))
prefs = bpy.context.preferences.system
if not prefs.use_online_access:
    prefs.use_online_access = True
    bpy.ops.wm.save_userpref()
log("online_access", bpy.app.online_access)

from bl_ext.user_default.anyimage.runtime import runtime
from bl_ext.user_default.anyimage.ai_preferences import storage_root

log("state", runtime.state(), "root", storage_root())
if runtime.state() == "UNAVAILABLE":
    runtime.setup(target=str(storage_root()), mirror=True, online=True)
    log("setup started")

deadline = time.time() + 75 * 60
last = None
while time.time() < deadline:
    runtime._tick()
    op = runtime._operation
    state = runtime.state()
    line = f"{time.strftime('%H:%M:%S')} state={state} op={op.name if op else None} prog={round(op.progress,3) if op else None} msg={op.message if op else ''} jobs={len(runtime.jobs)}"
    if line != last:
        log(line)
        last = line
    if op is None and not runtime.jobs and state in {"IDLE", "OFFLINE", "ERROR"}:
        break
    time.sleep(1.0)

log("final", runtime.state(), "jobs", len(runtime.jobs))
log("inspect", runtime.inspect_installation(storage_root()))
log("=== end", time.strftime("%H:%M:%S"))
