import os
import time
import traceback

import bpy

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_setup2.log")


def log(*a):
    line = " ".join(str(x) for x in a)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


with open(LOG, "w", encoding="utf-8") as f:
    f.write("=== start %s\n" % time.strftime("%H:%M:%S"))

prefs = bpy.context.preferences.system
if not prefs.use_online_access:
    prefs.use_online_access = True
    bpy.ops.wm.save_userpref()
log("online_access", bpy.app.online_access)

from bl_ext.user_default.anyimage.runtime import runtime
from bl_ext.user_default.anyimage.ai_preferences import storage_root

log("state", runtime.state(), "root", storage_root())
try:
    runtime.setup(target=str(storage_root()), mirror=False, online=True)
    log("setup started")
except Exception:
    log("setup exception:\n" + traceback.format_exc())

deadline = time.time() + 75 * 60
last = None
while time.time() < deadline:
    try:
        runtime._tick()
    except Exception:
        log("tick exception:\n" + traceback.format_exc())
    op = runtime._operation
    state = runtime.state()
    prog = getattr(op, "progress", None) if op is not None else None
    msg = getattr(op, "message", "") if op is not None else ""
    snap = (state, prog, msg)
    if snap != last:
        log(time.strftime("%H:%M:%S"), "state=%s op=%s prog=%s msg=%s jobs=%s" % (
            state, getattr(op, "kind", None) if op else None, prog, msg, len(runtime.jobs)))
        last = snap
    if op is None and not runtime.jobs and state in {"IDLE", "OFFLINE", "ERROR"}:
        log("settled at", state)
        break
    time.sleep(1.0)
log("done", runtime.state())
