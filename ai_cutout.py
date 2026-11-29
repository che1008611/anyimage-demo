import shutil, time, traceback
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector

ROOT = Path(r"D:\数据opencode\projects\anyimage-demo")
RENDERS = ROOT / "renders"
SRC = Path(r"C:\Users\<user>\.qoder\tmp\C--Users-che-Documents-Qoder-2026-11-09-513fb925\images\513fb925-fbad-49b2-8d58-8ae3341b0d68\98d0eb98-10ee-43bf-8a6f-ab599c992696.png")
LOG = ROOT / "ai_cutout.log"

def log(*a):
    line = " ".join(str(x) for x in a)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)

with open(LOG, "w", encoding="utf-8") as f:
    f.write("=== start %s\n" % time.strftime("%H:%M:%S"))

bpy.ops.wm.read_homefile(use_empty=True)
scene = bpy.context.scene

from bl_ext.user_default.anyimage.runtime import runtime
from bl_ext.user_default.anyimage.ai_preferences import (
    configured_geometry_model, configured_background_model, configured_max_ai_input_size,
)
from bl_ext.user_default.anyimage.common.ai import geometry_job_parameters, production_device
from bl_ext.user_default.anyimage.common.color_image import prepare_material_color_input
from bl_ext.user_default.anyimage.common.job_image import material_analysis_input
from bl_ext.user_default.anyimage.common.image import image_content_signature
from bl_ext.user_default.anyimage.operators.depth_plane.object import create_depth_plane_from_result

assert runtime.can_submit(), runtime.state()
prefs = bpy.context.preferences.addons["bl_ext.user_default.anyimage"].preferences
resolution_level = int(getattr(prefs, "geometry_resolution_level", 5))
max_input = configured_max_ai_input_size(bpy.context)
geo_model = configured_geometry_model(bpy.context)
bg_model = configured_background_model(bpy.context)
device = production_device().lower()
log("models", bg_model, geo_model, "res", resolution_level, "device", device)

def pump_until(job, label, timeout=30 * 60):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        runtime._tick()
        snap = (job.state, job.progress)
        if snap != last:
            log(label, "state=%s prog=%s" % snap)
            last = snap
        if job.done:
            return
        time.sleep(0.3)
    raise TimeoutError(label)

# ---- 1. background removal (BiRefNet) ----
holder = {}
job = runtime.submit("remove_background", {
    "input": str(SRC), "model": bg_model, "device": device,
}, on_done=lambda j: holder.__setitem__("job", j))
pump_until(job, "remove_background")
log("remove_background", job.state, job.error)
assert job.state == "succeeded", job.error
foreground = job.result.file("foreground")
cutout = ROOT / "cutout.png"
shutil.copyfile(foreground, cutout)
log("cutout saved", cutout, cutout.stat().st_size)

# ---- 2. depth plane from the cutout ----
img = bpy.data.images.load(str(cutout))
img.pack()
empty = bpy.data.objects.new("src_depth_cutout", None)
empty.empty_display_type = "IMAGE"
empty.use_empty_image_alpha = True
empty.empty_display_size = 5.0
empty.data = img
scene.collection.objects.link(empty)
bpy.context.view_layer.update()

color_path = prepare_material_color_input(empty.data)
input_path = material_analysis_input(color_path)
params = {
    **geometry_job_parameters(input_path, geo_model, resolution_level),
    "max_input_size": int(max_input),
    "plane_type": "DEPTH",
}
stub = SimpleNamespace(
    _source_object=empty,
    _source_image=empty.data,
    _source_signature=image_content_signature(empty.data),
    color_path=str(color_path),
)
result_holder = {}

def on_done(j):
    result_holder["job"] = j
    if j.state != "succeeded":
        log("geometry failed", j.error)
        return
    try:
        before = set(bpy.data.objects)
        create_depth_plane_from_result(
            bpy.context, j.result, stub,
            plane_type="DEPTH", undo_label="Convert to Depth Plane",
        )
        new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        result_holder["plane"] = new[0] if new else None
        log("plane created", result_holder.get("plane"))
    except Exception:
        result_holder["error"] = traceback.format_exc()
        log("apply failed:\n" + result_holder["error"])

job2 = runtime.submit("generate_depth_plane_geometry", params, on_done=on_done)
pump_until(job2, "generate_depth_plane_geometry")
plane = result_holder.get("plane")
assert plane is not None, result_holder.get("error") or "no plane"

# stand upright facing -Y
plane.matrix_world = Matrix.Rotation(1.5707963267948966, 4, "X") @ plane.matrix_world
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = plane.evaluated_get(dg)
me = ev.to_mesh()
zs = [(plane.matrix_world @ v.co).z for v in me.vertices]
ev.to_mesh_clear()
plane.location.z -= min(zs)
bpy.context.view_layer.update()

# ---- 3. studio ----
def new_mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

fm = bpy.data.meshes.new("floor")
fm.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], (), ((0, 1, 2, 3),))
floor = bpy.data.objects.new("Floor", fm)
floor.data.materials.append(new_mat("Floor", (0.12, 0.13, 0.15), 0.35))
scene.collection.objects.link(floor)

def area(name, loc, energy, size_, color=(1, 1, 1), target=(0, 0, 2.2)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = size_
    d.color = color
    o = bpy.data.objects.new(name, d)
    o.location = loc
    scene.collection.objects.link(o)
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()
    return o

area("Key", (-5, -5, 5.5), 1100, 3.0, (1, 0.96, 0.9))
area("Rake", (6.5, -1.5, 3.2), 900, 1.2, (0.8, 0.88, 1.0))
area("Fill", (4, -6, 2.0), 220, 5.0, (0.8, 0.9, 1.0))

world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
bg_node = next(n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground")
bg_node.inputs[0].default_value = (0.02, 0.025, 0.03, 1)

cam_d = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
tgt = bpy.data.objects.new("tgt", None)
tgt.location = (0, 0, 2.3)
scene.collection.objects.link(tgt)
c = cam.constraints.new("TRACK_TO")
c.target = tgt
c.track_axis = "TRACK_NEGATIVE_Z"
c.up_axis = "UP_Y"

scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 96
scene.render.resolution_x = 1440
scene.render.resolution_y = 1600
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

def shot(name, loc, tgt_loc=(0, 0, 2.3), lens=60, w=1440, h=1600):
    cam_d.lens = lens
    tgt.location = tgt_loc
    cam.location = loc
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    bpy.context.view_layer.update()
    scene.render.filepath = str(RENDERS / name)
    bpy.ops.render.render(write_still=True)
    log("RENDERED", name)

shot("ai_cutout_front.png", (0.8, -15.5, 3.0), lens=62)
shot("ai_cutout_rake.png", (9.0, -12.0, 3.4), lens=75)
shot("ai_cutout_closeup.png", (3.2, -8.0, 2.9), (0, 0, 2.5), lens=85)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "ai_depth_cutout.blend"))
log("DONE")
