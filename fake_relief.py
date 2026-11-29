import bpy, numpy as np
from pathlib import Path
from mathutils import Vector

ROOT = Path(r"D:\数据opencode\projects\anyimage-demo")
RENDERS = ROOT / "renders"
SRC = Path(r"C:\Users\<user>\.qoder\tmp\C--Users-che-Documents-Qoder-2026-11-09-513fb925\images\513fb925-fbad-49b2-8d58-8ae3341b0d68\98d0eb98-10ee-43bf-8a6f-ab599c992696.png")

bpy.ops.wm.read_homefile(use_empty=True)
scene = bpy.context.scene

img = bpy.data.images.load(str(SRC))
img.pack()
w, h = img.size
px = np.empty(w * h * 4, dtype=np.float32)
img.pixels.foreach_get(px)
rgba = px.reshape(h, w, 4)[::-1]          # top-down
rgb = rgba[..., :3]

border = np.concatenate([rgb[:8].reshape(-1, 3), rgb[-8:].reshape(-1, 3),
                         rgb[:, :8].reshape(-1, 3), rgb[:, -8:].reshape(-1, 3)])
bg = np.median(border, axis=0)
diff = np.linalg.norm(rgb - bg, axis=-1)
mask = np.clip(diff / 0.22, 0, 1) ** 0.75 * rgba[..., 3]

def box_blur(a, r=3):
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)

mask = box_blur(box_blur(mask, 3), 3)
luma = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
height = (mask * 0.42 + (1.0 - luma) * 0.03).astype(np.float32)

N = 300
size = 5.0
ys = np.linspace(0, h - 1, N + 1)
xs = np.linspace(0, w - 1, N + 1)
grid = height[np.ix_(ys.astype(int), xs.astype(int))]   # rows = top->bottom

coords = []
for j in range(N + 1):
    for i in range(N + 1):
        x = (i / N - 0.5) * size
        z = (0.5 - j / N) * size
        coords.append((x, -float(grid[j, i]), z))

faces, uvs = [], []
for j in range(N):
    for i in range(N):
        a = j * (N + 1) + i
        faces.append((a, a + 1, a + N + 2, a + N + 1))
        u0, v0 = i / N, 1 - j / N
        u1, v1 = (i + 1) / N, 1 - (j + 1) / N
        uvs.append(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))

mesh = bpy.data.meshes.new("relief")
mesh.from_pydata(coords, (), faces)
mesh.update()
uv_layer = mesh.uv_layers.new(name="UVMap")
flat = [uv for face_uv in uvs for uv in face_uv]
uv_layer.data.foreach_set("uv", [c for uv in flat for c in uv])
for p in mesh.polygons:
    p.use_smooth = True

obj = bpy.data.objects.new("Relief_Fake", mesh)
scene.collection.objects.link(obj)
solid = obj.modifiers.new("Solidify", "SOLIDIFY")
solid.thickness = 0.06
solid.offset = 1.0

mat = bpy.data.materials.new("Relief Art")
mat.use_nodes = True
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = img
tex.interpolation = "Cubic"
tex.location = (-420, 220)
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.55
mesh.materials.append(mat)

# ground the relief
bpy.context.view_layer.update()
min_z = min((obj.matrix_world @ v.co).z for v in mesh.vertices)
obj.location.z -= min_z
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

def shot(name, loc, tgt_loc=(0, 0, 2.3), lens=60):
    cam_d.lens = lens
    tgt.location = tgt_loc
    cam.location = loc
    bpy.context.view_layer.update()
    scene.render.filepath = str(RENDERS / name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)

shot("relief_front.png", (1.2, -17, 3.2))
shot("relief_rake.png", (8.5, -12.5, 3.6), lens=70)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "fake_relief.blend"))
print("DONE")
