import bpy, math
from pathlib import Path
from mathutils import Vector

ROOT = Path(r"D:\数据opencode\projects\anyimage-demo")
RENDERS = ROOT / "renders"
RENDERS.mkdir(parents=True, exist_ok=True)
SRC = Path(r"C:\Users\<user>\.qoder\tmp\C--Users-che-Documents-Qoder-2026-11-09-513fb925\images\513fb925-fbad-49b2-8d58-8ae3341b0d68\98d0eb98-10ee-43bf-8a6f-ab599c992696.png")

bpy.ops.wm.read_homefile(use_empty=True)
scene = bpy.context.scene

# ---- 1. AnyImage: image empty as if pasted with Ctrl+Shift+V ----
img = bpy.data.images.load(str(SRC))
img.pack()
ref = bpy.data.objects.new("anyimage_ref", None)
ref.empty_display_type = "IMAGE"
ref.use_empty_image_alpha = True
ref.empty_display_size = 5.0
ref.data = img
scene.collection.objects.link(ref)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
ref.select_set(True)
bpy.context.view_layer.objects.active = ref
bpy.context.view_layer.update()

assert bpy.ops.anyimage.convert_to_plane() == {"FINISHED"}
plane = bpy.context.object
plane.name = "AnyImage_Maid"
mod = plane.modifiers[0]

from bl_ext.user_default.anyimage.common.object import modifier_input_identifier, set_modifier_input
for nm, val in (("Subdivide", 2), ("Thickness", 0.18)):
    set_modifier_input(mod, modifier_input_identifier(mod.node_group, nm), val)
plane.update_tag()
bpy.context.view_layer.update()

# ---- 2. AnyImage: bake the node-group geometry into a real mesh ----
bpy.context.view_layer.objects.active = plane
assert bpy.ops.anyimage.bake_mesh() == {"FINISHED"}
print("BAKED", len(plane.data.vertices), len(plane.data.polygons), tuple(round(v, 3) for v in plane.dimensions))

# stand the baked card upright and rest it on the ground
plane.rotation_euler = (0.0, 0.0, 0.0)
bpy.context.view_layer.update()
min_z = min((plane.matrix_world @ v.co).z for v in plane.data.vertices)
plane.location.z -= min_z

# ---- 3. studio scene ----
def new_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat

floor_mesh = bpy.data.meshes.new("floor")
size = 60
floor_mesh.from_pydata([(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], (), ((0, 1, 2, 3),))
floor = bpy.data.objects.new("Floor", floor_mesh)
floor.data.materials.append(new_material("Studio Floor", (0.14, 0.15, 0.17), 0.35))
scene.collection.objects.link(floor)

back_mesh = bpy.data.meshes.new("backdrop")
back_mesh.from_pydata([(-30, 14, 0), (30, 14, 0), (30, 14, 30), (-30, 14, 30)], (), ((0, 1, 2, 3),))
backdrop = bpy.data.objects.new("Backdrop", back_mesh)
backdrop.data.materials.append(new_material("Backdrop", (0.22, 0.24, 0.28), 0.8))
scene.collection.objects.link(backdrop)

# accent ring on floor
bpy.ops.mesh.primitive_torus_add(major_radius=2.6, minor_radius=0.02, location=(0, 0, 0.02))
ring = bpy.context.object
ring.name = "Accent Ring"
ring.data.materials.append(new_material("Accent", (0.35, 0.55, 0.95), 0.3, 0.4))

def area_light(name, loc, energy, size, color=(1, 1, 1)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    scene.collection.objects.link(obj)
    direction = Vector((0, 0, 1.2)) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj

area_light("Key", (-4.2, -5.0, 5.2), 900, 4.0, (1.0, 0.96, 0.9))
area_light("Fill", (5.0, -4.0, 2.6), 320, 5.0, (0.75, 0.85, 1.0))
area_light("Rim", (2.6, 4.6, 4.4), 700, 3.0, (0.7, 0.85, 1.0))

world = bpy.data.worlds.new("Studio World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes  # ensure tree
bg = next(n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground")
bg.inputs[0].default_value = (0.03, 0.035, 0.045, 1)
bg.inputs[1].default_value = 1.0

# ---- 4. camera ----
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 62
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = bpy.data.objects.new("cam_target", None)
target.location = (0, 0, 1.35)
scene.collection.objects.link(target)
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"

# ---- 5. render settings ----
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 96
scene.render.resolution_x = 1440
scene.render.resolution_y = 1800
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

def render(name, loc, tgt=(0, 0, 2.1), lens=55):
    cam_data.lens = lens
    target.location = tgt
    cam.location = loc
    bpy.context.view_layer.update()
    scene.render.filepath = str(RENDERS / name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)

render("hero.png", (0.4, -16.5, 3.0), (0, 0, 2.45))
render("three_quarter.png", (-8.0, -14.2, 3.6), (0, 0, 2.2))
render("edge_closeup.png", (5.6, -2.6, 1.1), (2.5, 0.0, 1.0), lens=85)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "anyimage_maid_standee.blend"))
print("DONE")
