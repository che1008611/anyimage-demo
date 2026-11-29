import bpy, math

ROOT = r"D:\数据opencode\projects\anyimage-demo"
bpy.ops.wm.open_mainfile(filepath=ROOT + r"\anyimage_maid_standee.blend")
scene = bpy.context.scene
cam = scene.camera
bpy.data.objects["Backdrop"].hide_render = True
target = bpy.data.objects["cam_target"]
target.location = (0, 0, 2.45)
cam.data.lens = 55

scene.render.resolution_x = 1080
scene.render.resolution_y = 1350
scene.eevee.taa_render_samples = 64
scene.frame_start = 1
scene.frame_end = 72
scene.render.fps = 24

radius, height = 16.5, 3.1
for f in range(1, 73):
    t = (f - 1) / 72 * math.tau
    cam.location = (radius * math.sin(t), -radius * math.cos(t), height)
    cam.keyframe_insert("location", frame=f)

for f in range(1, 73):
    scene.frame_set(f)
    cam.keyframe_insert("location", frame=f)

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = ROOT + r"\renders\frames\frame_"

scene.frame_set(1)
bpy.ops.render.render(animation=True)
print("TURNTABLE_DONE")
