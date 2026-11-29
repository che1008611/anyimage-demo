import time, traceback
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Vector

ROOT = Path(r"D:\数据opencode\projects\anyimage-demo")
RENDERS = ROOT / "renders"
RENDERS.mkdir(parents=True, exist_ok=True)
SRC = Path(r"C:\Users\<user>\.qoder\tmp\C--Users-che-Documents-Qoder-2026-11-09-513fb925\images\513fb925-fbad-49b2-8d58-8ae3341b0d68\98d0eb98-10ee-43bf-8a6f-ab599c992696.png")
LOG = ROOT / "ai_relief.log"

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
from bl_ext.user_default.anyimage.ai_preferences import configured_geometry_model, configured_max_ai_input_size
from bl_ext.user_default.anyimage.common.ai import geometry_job_parameters
from bl_ext.user_default.anyimage.common.color_image import prepare_material_color_input, cleanup_material_color_input
from bl_ext.user_default.anyimage.common.job_image import material_analysis_input
from bl_ext.user_default.anyimage.common.image import image_content_signature
from bl_ext.user_default.anyimage.operators.depth_plane.object import create_depth_plane_from_result

log("state", runtime.state())
assert runtime.can_submit(), "runtime cannot submit: %s" % runtime.state()

prefs = bpy.context.preferences.addons["bl_ext.user_default.anyimage"].preferences
resolution_level = int(getattr(prefs, "geometry_resolution_level", 5))
max_input = configured_max_ai_input_size(bpy.context)
model = configured_geometry_model(bpy.context)
log("model", model, "res", resolution_level, "max_input", max_input)

created = []

def make_source_empty(name, location=(0, 0, 0)):
    img = bpy.data.images.load(str(SRC))
    img.pack()
    img.name = name + "_img"
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "IMAGE"
    obj.use_empty_image_alpha = True
    obj.empty_display_size = 5.0
    obj.data = img
    obj.location = location
    scene.collection.objects.link(obj)
    return obj

def run_plane(plane_type, location):
    empty = make_source_empty("src_" + plane_type.lower(), location)
    bpy.context.view_layer.update()
    color_path = None
    holder = {"job": None, "error": None}
    try:
        color_path = prepare_material_color_input(empty.data)
        input_path = material_analysis_input(color_path)
        params = {
            **geometry_job_parameters(input_path, model, resolution_level),
            "max_input_size": int(max_input),
            "plane_type": plane_type,
        }
        log(plane_type, "submitting", params["input"])
        stub = SimpleNamespace(
            _source_object=empty,
            _source_image=empty.data,
            _source_signature=image_content_signature(empty.data),
            color_path=str(color_path),
        )

        def on_done(job):
            holder["job"] = job
            if job.state == "succeeded":
                try:
                    before = set(bpy.data.objects)
                    create_depth_plane_from_result(
                        bpy.context, job.result, stub,
                        plane_type=plane_type,
                        undo_label="Convert to %s" % plane_type.title(),
                    )
                    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
                    holder["plane"] = new[0] if new else None
                    if holder["plane"] is None:
                        raise RuntimeError("no mesh object created")
                    log(plane_type, "plane created", holder["plane"].name)
                except Exception:
                    holder["error"] = traceback.format_exc()
                    log(plane_type, "apply failed:\n" + holder["error"])
            else:
                holder["error"] = job.error or "job failed"
                log(plane_type, "job failed:", holder["error"])

        runtime.submit("generate_depth_plane_geometry", params, on_done=on_done)

        deadline = time.time() + 30 * 60
        last = None
        while time.time() < deadline:
            runtime._tick()
            jobs = runtime.jobs
            job = holder["job"]
            snap = (job.state if job else None, job.progress if job else None, len(jobs))
            if snap != last:
                log(plane_type, "state=%s prog=%s jobs=%s" % snap)
                last = snap
            if job is not None and job.done:
                break
            time.sleep(0.3)
        if holder.get("plane") is None:
            raise RuntimeError(holder["error"] or "job did not produce a plane")
        created.append(holder["plane"])
        return holder["plane"]
    finally:
        cleanup_material_color_input(color_path)

try:
    relief = run_plane("RELIEF", (0, 0, 0))
except Exception:
    log("RELIEF FAILED:\n" + traceback.format_exc())
    relief = None

try:
    depth = run_plane("DEPTH", (0, 0, 0))
except Exception:
    log("DEPTH FAILED:\n" + traceback.format_exc())
    depth = None

log("created", len(created))

# stand the planes upright (plugin lays them flat) and face the camera
from mathutils import Matrix
for obj in created:
    obj.matrix_world = Matrix.Rotation(1.5707963267948966, 4, "X") @ obj.matrix_world
bpy.context.view_layer.update()

# place side by side
if relief and depth:
    relief.location.x -= 2.9
    depth.location.x += 2.9
bpy.context.view_layer.update()

def ground(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    zs = [(obj.matrix_world @ v.co).z for v in me.vertices]
    ev.to_mesh_clear()
    obj.location.z -= min(zs)

for obj in created:
    ground(obj)
bpy.context.view_layer.update()

# ---- studio ----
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

if relief and depth:
    shot("ai_pair.png", (0.0, -24, 4.0), (0, 0, 2.3), lens=55, w=1920, h=1200)
if relief:
    shot("ai_relief_front.png", (1.2, -17, 3.2))
    shot("ai_relief_rake.png", (8.5, -12.5, 3.6), lens=70)
if depth:
    if relief:
        depth.location.x = 0
        relief.location.x = -6.5
        bpy.context.view_layer.update()
    shot("ai_depth_front.png", (1.2, -17, 3.2))
    shot("ai_depth_rake.png", (8.5, -12.5, 3.6), lens=70)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "ai_planes.blend"))
log("DONE relief=%s depth=%s" % (bool(relief), bool(depth)))
