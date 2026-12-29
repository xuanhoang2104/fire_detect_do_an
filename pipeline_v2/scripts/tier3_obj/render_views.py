"""Blender (bpy) — render mo hinh 3D Objaverse tu NHIEU GOC (nen trong suot) de dan len khung camera that. 18/10/2026.
Chay: blender.exe -b --factory-startup -P render_views.py -- <models.json> <thu_muc_ra> <so_goc> <do_phan_giai>
Moi goc: phuong vi ngau nhien 0-360 do, goc ngang 0-75 do (uu tien nhin tu tren xuong nhu camera gan tuong/tran), khoang cach
1.6-2.6 lan kich thuoc vat, anh sang ngau nhien (nen xam + mat troi + den diem am/lanh). Cycles GPU, 24 mau + khu nhieu."""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
MODELS, OUT, NV, RES = argv[0], argv[1], int(argv[2]), int(argv[3])
rng = random.Random(0)

prefs = bpy.context.preferences.addons["cycles"].preferences
for dt in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dt
        prefs.get_devices()
        if any(d.type == dt for d in prefs.devices):
            break
    except Exception:  # noqa: BLE001
        continue
for d in prefs.devices:
    d.use = d.type != "CPU"
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "GPU"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = RES
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras, bpy.data.textures):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)


def bbox():
    pts = [ob.matrix_world @ Vector(c) for ob in bpy.data.objects if ob.type == "MESH" for c in ob.bound_box]
    if not pts:
        return None
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
done = []
models = json.load(open(MODELS, encoding="utf-8"))
for m in models:
    try:
        clear()
        bpy.ops.import_scene.gltf(filepath=m["path"])
        bb = bbox()
        if bb is None:
            continue
        lo, hi = bb
        size = max((hi - lo).x, (hi - lo).y, (hi - lo).z)
        if size <= 0:
            continue
        roots = [ob for ob in bpy.data.objects if ob.parent is None]
        center = (lo + hi) / 2
        for ob in roots:
            ob.location = (ob.location - center) / size
            ob.scale = ob.scale / size
        bpy.context.view_layer.update()
        cam_data = bpy.data.cameras.new("cam")
        cam_data.lens = 35
        cam = bpy.data.objects.new("cam", cam_data)
        sc.collection.objects.link(cam)
        sc.camera = cam
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        pt = bpy.data.objects.new("pt", bpy.data.lights.new("pt", "POINT"))
        sc.collection.objects.link(sun)
        sc.collection.objects.link(pt)
        os.makedirs(f"{OUT}/{m['dir']}", exist_ok=True)
        for k in range(NV):
            az = rng.uniform(0, 2 * math.pi)
            el = math.radians(rng.choice([rng.uniform(0, 20), rng.uniform(20, 50), rng.uniform(40, 75)]))
            dist = rng.uniform(1.6, 2.6)
            cam.location = Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
            cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
            g = rng.uniform(0.15, 0.9)
            bg.inputs[0].default_value = (g, g * rng.uniform(0.9, 1.05), g * rng.uniform(0.85, 1.1), 1)
            bg.inputs[1].default_value = rng.uniform(0.3, 1.2)
            sun.data.energy = rng.uniform(0.5, 4)
            sun.rotation_euler = (rng.uniform(0, 1.2), rng.uniform(-0.8, 0.8), rng.uniform(0, 6.28))
            warm = rng.random() < 0.5
            pt.data.color = (1.0, 0.75, 0.5) if warm else (0.85, 0.9, 1.0)
            pt.data.energy = rng.uniform(0, 150)
            pt.location = Vector((rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(0.3, 2.0)))
            sc.render.filepath = f"{OUT}/{m['dir']}/{m['uid']}_{k:02d}.png"
            bpy.ops.render.render(write_still=True)
            done.append({"uid": m["uid"], "vi": m["vi"], "file": sc.render.filepath, "az": math.degrees(az), "el": math.degrees(el)})
        print("RENDER OK", m["vi"], m["uid"], flush=True)
    except Exception as e:  # noqa: BLE001
        print("RENDER LOI", m.get("uid"), e, flush=True)
json.dump(done, open(f"{OUT}/renders.json", "w", encoding="utf-8"), ensure_ascii=False)
print("XONG RENDER", len(done), flush=True)
