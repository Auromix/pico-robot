"""Headless Blender 4.5. Creates the original model, UVs, material graph and portable mesh."""

import argparse
import collections
import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from palette import COLOURS, TEXTURES, linear, physical, texture
from turned import stone_net

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--scene", default="cloud_home")
parser.add_argument("--quality", type=int, default=2, choices=(1, 2, 3))
parser.add_argument("--render", nargs="*", default=[])
parser.add_argument("--width", type=int, default=960)
parser.add_argument("--samples", type=int, default=12)
parser.add_argument("--blend", action="store_true")
parser.add_argument("--metal", action="store_true")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
out = root / "dist" / args.scene
base = root / "scenes" / args.scene
s = json.loads((root / "host/pico_robot/worlds.json").read_text())[args.scene]
forms = json.loads((out / "forms.json").read_text())

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 7
scene.cycles.diffuse_bounces = 5
scene.cycles.sample_clamp_indirect = 9.5
scene.cycles.blur_glossy = 0.5
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.035
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.95
scene.render.film_transparent = False
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = "PNG"
scene.render.use_stamp_filename = False
scene.render.use_stamp_date = False
scene.render.image_settings.color_mode = "RGB"
if args.metal:
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.refresh_devices()
        if any(dev.type == "METAL" for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == "METAL"
            scene.cycles.device = "GPU"
    except (TypeError, KeyError, RuntimeError, AttributeError) as e:
        print("CPU fallback", e)


def lathe(bm, profile, steps):
    rows = []
    for row, (r, z) in enumerate(profile):
        if row + 1 == len(profile) and profile[0] == profile[-1]:
            rows.append(rows[0])
        elif not r:
            rows.append([bm.verts.new((0, 0, z))] * steps)
        else:
            rows.append(
                [
                    bm.verts.new(
                        (
                            r * math.cos(i * 2 * math.pi / steps),
                            r * math.sin(i * 2 * math.pi / steps),
                            z,
                        )
                    )
                    for i in range(steps)
                ]
            )
    for a, b in pairwise(rows):
        for i in range(steps):
            vs = list(dict.fromkeys([a[i - 1], a[i], b[i], b[i - 1]]))
            if len(vs) >= 3:
                bm.faces.new(vs)
    return {v: i for i, ring in enumerate(rows) for v in ring}


def mesh(part):
    if part["kind"] == "codex":
        from bindery import bound_volume

        return bound_volume(part)
    if part["kind"] in ("print", "dial"):
        (a, b, c, d), angle = part["data"]
        w, h, _ = part["size"]
        trans = Euler(part["rotation"]).to_matrix()
        offset = Vector(part["center"])

        def vertex(s, t):
            u = (a + (c - a) * s) / 2048
            v = 1 - (b + (d - b) * (1 - t)) / 2048
            if angle:
                f = angle * (s - 0.5)
                n = Vector((math.sin(f), -math.cos(f), 0))
                loc = n * (w * 0.5) + Vector((0, 0, (t - 0.5) * h))
            else:
                n = Vector((0, 0, 1))
                loc = Vector(((s - 0.5) * w, (t - 0.5) * h, 0))
            return (*(offset + trans @ loc), *(trans @ n), u, v)

        if part["kind"] == "dial":
            center = vertex(0.5, 0.5)
            edge = [
                vertex(
                    0.5 + 0.5 * math.cos(j * math.pi / 24),
                    0.5 + 0.5 * math.sin(j * math.pi / 24),
                )
                for j in range(48)
            ]
            return [(center, edge[i - 1], edge[i]) for i in range(len(edge))]
        faces = []
        count = 48 if angle else 1
        for i in range(count):
            p0 = vertex(i / count, 0)
            p1 = vertex((i + 1) / count, 0)
            p2 = vertex((i + 1) / count, 1)
            p3 = vertex(i / count, 1)
            faces.extend([(p0, p1, p2), (p0, p2, p3)])
        return faces
    if part["kind"] == "arc":
        result = []
        # The horizon lies just below standing eye height.
        for k in (0, 1):

            def point(j, z, k=k):
                t = (j / 48 - 0.5) * math.pi
                signed = t + math.pi * k
                u = 0.147 + 0.134 * t + 0.157 * k
                v = 0.516 + 0.223 * math.atan((z - 0.58) / 84)
                return (
                    7 + 84 * math.sin(signed),
                    -1.7 + 84 * math.cos(signed),
                    z,
                    -math.sin(signed),
                    -math.cos(signed),
                    0,
                    u,
                    v,
                )

            for i in range(48):
                for z0, z1 in [(-54, -6), (-6, 0.55), (0.55, 8), (8, 36), (36, 101)]:
                    a, b, c, d = (
                        point(i, z0),
                        point(i + 1, z0),
                        point(i + 1, z1),
                        point(i, z1),
                    )
                    result.extend([(a, b, c), (a, c, d)])
        return result
    if part["kind"] not in ("box", "sphere", "beam", "cylinder", "lathe"):
        from tailor import custom

        return custom(part)
    bm = bmesh.new()
    kind = part["kind"]
    a, b, h = part["size"]
    smooth = part["smooth"]
    bevel = 0
    direction = Euler(part["rotation"]).to_matrix()
    if kind == "box":
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=(a, b, h), verts=bm.verts[:])
        bevel = min(part["edge"], min(a, b, h) * 0.47)
        if (bevel >= 0.0019 and min(a, b, h) > 0.004) or part["data"] and bevel > 0:
            segments = (
                1 if bevel < 0.012 else min(args.quality, 2) if bevel < 0.036 else args.quality + 1
            )
            if part["data"]:
                segments = part["data"][0]
            bmesh.ops.bevel(
                bm,
                geom=bm.edges[:],
                offset=bevel,
                segments=segments,
                profile=0.5,
                affect="EDGES",
            )
        else:
            bevel = 0
    elif kind == "cylinder" or kind == "beam":
        if kind == "beam":
            direction = (
                Vector((0, 0, 1))
                .rotation_difference(Vector(part["data"][0]).normalized())
                .to_matrix()
            )
        n = part["data"][-1]
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=n,
            radius1=a / 2,
            radius2=b / 2,
            depth=h,
        )
    elif kind == "sphere":
        n = part["data"][0]
        bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(n // 2, 4), radius=0.5)
        bmesh.ops.scale(bm, vec=(a, b, h), verts=bm.verts[:])
    elif kind == "lathe":
        rings = lathe(bm, *part["data"])
        if part["material"] == "stone":
            _, radial_scale = stone_net(part["data"][0])
    else:
        raise ValueError(kind)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    coords = [tuple(v.co) for v in bm.verts]
    ext = [max(v[j] for v in coords) - min(v[j] for v in coords) for j in range(3)]
    if max(abs(x - y) for x, y in zip(ext, (a, b, h))) > max(0.025, max(a, b, h) * 0.20):
        raise ValueError(("Unexpected dimensions", part, ext))
    # Correct normals for flat caps and rounded trim. Split normals per face corner.
    normals = {}
    for v in bm.verts:
        weights = [(f.normal.copy(), f.calc_area()) for f in v.link_faces]
        total = Vector((0, 0, 0))
        for n, w in weights:
            total += n * (math.sqrt(w) if bevel else 1.0)
        normals[v] = (direction @ total).normalized()
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.normal_update()
    origin = Vector(part["center"])
    positions = {v: direction @ v.co + origin for v in bm.verts}
    tex = texture(part["material"])
    scale = TEXTURES[tex][0] if tex else 1.0
    if kind == "box" and part["data"]:
        scale /= part["data"][1]
    offset = (0, 0) if tex == "wood_floor" else (origin.x * 0.312 + origin.z * 0.8, origin.y * 0.76)
    result = []
    for face in bm.faces:
        if face.calc_area() < 1.0e-12:
            continue
        axis = max(range(3), key=lambda k: abs(face.normal[k]))
        row = []
        for v in face.verts:
            p = positions[v]
            n = normals[v]
            if (not smooth and not bevel) or (
                kind in ("cylinder", "beam") and abs(face.normal.z) > 0.99
            ):
                n = direction @ face.normal
            elif kind in ("cylinder", "beam"):
                n = direction @ Vector((v.co.x, v.co.y, 0)).normalized()
            elif kind == "sphere":
                n = direction @ Vector((v.co.x / a**2, v.co.y / b**2, v.co.z / h**2)).normalized()
            if kind == "lathe" and abs(face.normal.z) > 0.997 and part["material"] != "smoke":
                n = direction @ face.normal
            co = v.co
            uv = (co.y, co.x) if axis == 2 else ((co.x, co.z) if axis == 1 else (co.y, co.z))
            if kind in ("lathe", "cylinder") and axis != 2 and tex:
                a0 = math.atan2(face.verts[0].co.y, face.verts[0].co.x)
                theta = a0 + math.remainder(math.atan2(co.y, co.x) - a0, 2 * math.pi)
                uv = (
                    theta * scale / (2 * math.pi) * max(1, round(a * math.pi / scale)),
                    co.z,
                )
            if kind == "lathe" and part["material"] == "stone":
                ratio = radial_scale[rings[v]]
                uv = (co.x * ratio, co.y * ratio)
            if tex:
                uv = (uv[0] / scale + offset[0] % 1, uv[1] / scale + offset[1] % 1)
            else:
                uv = (0.0, 0.0)
            row.append((*p, *n, *uv))
        # Triangulation can reorder output faces between Blender runs. Preserve
        # winding, start at a canonical corner and sort inside this form only.
        first = row.index(min(row))
        result.append(row[first:] + row[:first])
    result.sort()
    closed = all(e.is_manifold for e in bm.edges)
    bm.free()
    if not closed or not result:
        raise ValueError(("Open or empty geometry", part))
    return result


materials = {}


def pbr(folder, name):
    path = base / folder / (name + ".jpg")
    return path if path.exists() else path.with_suffix(".png")


def material(name):
    if name in materials:
        return materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    rgb = linear(COLOURS[name])
    m.diffuse_color = (*rgb, 1)
    graph = m.node_tree
    principled = graph.nodes.get("Principled BSDF")
    rough, metal = physical(name)
    principled.inputs["Base Color"].default_value = (*rgb, 1)
    principled.inputs["Metallic"].default_value = metal
    principled.inputs["Roughness"].default_value = rough
    if name in ("print", "art", "bindery", "dressing"):
        artwork = graph.nodes.new("ShaderNodeTexImage")
        artwork.image = bpy.data.images.load(
            str(base / "textures" / (name + ".png")), check_existing=True
        )
        graph.links.new(artwork.outputs[0], principled.inputs["Base Color"])
    if name == "sky":
        t = graph.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(base / "textures" / "sky.jpg"), check_existing=True)
        graph.links.new(t.outputs[0], principled.inputs["Emission Color"])
        principled.inputs["Emission Strength"].default_value = 7.6
        principled.inputs["Base Color"].default_value = (0, 0, 0, 1)
        m.cycles.emission_sampling = "NONE"
    if name in ("peel", "jade", "terra", "box", "ivory", "rubber", "nut"):
        noise = graph.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 689.0 if name != "terra" else 393.0
        noise.inputs["Detail"].default_value = 2.5
        uv = graph.nodes.new("ShaderNodeTexCoord")
        graph.links.new(uv.outputs["Object"], noise.inputs["Vector"])
        bump = graph.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.426 if name == "peel" else 0.20
        bump.inputs["Distance"].default_value = 0.00083
        graph.links.new(noise.outputs[0], bump.inputs["Height"])
        graph.links.new(bump.outputs[0], principled.inputs["Normal"])
    if name == "light":
        principled.inputs["Emission Color"].default_value = (*rgb, 1)
        principled.inputs["Emission Strength"].default_value = 5.0 if name == "light" else 0.85
    tex = texture(name)
    if tex and name != "print":
        _, average, contrast = TEXTURES[tex]
        ref = linear(average)
        t = graph.nodes.new("ShaderNodeTexImage")
        t.location = (-965, 120)
        t.image = bpy.data.images.load(str(pbr("textures", tex)), check_existing=True)
        multiply = graph.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1
        multiply.inputs[2].default_value = (*(a / b for a, b in zip(rgb, ref)), 1.0)
        graph.links.new(t.outputs[0], multiply.inputs[1])
        multiply.location = (-665, 120)
        mix = graph.nodes.new("ShaderNodeMixRGB")
        mix.inputs[0].default_value = contrast
        mix.inputs[1].default_value = (*rgb, 1)
        graph.links.new(multiply.outputs[0], mix.inputs[2])
        graph.links.new(mix.outputs[0], principled.inputs["Base Color"])
        mix.location = (-376, 165)
        normal_path = pbr("pbr", tex + "_normal")
        if normal_path.exists():
            im = graph.nodes.new("ShaderNodeTexImage")
            im.location = (-947, -266)
            im.image = bpy.data.images.load(str(normal_path), check_existing=True)
            im.image.colorspace_settings.name = "Non-Color"
            normal = graph.nodes.new("ShaderNodeNormalMap")
            normal.uv_map = "Surface"
            normal.inputs[0].default_value = (
                0.49 if name in ("floor", "stone", "travertine", "oak", "nut", "plaster") else 0.87
            )
            normal.location = (-492, -292)
            graph.links.new(im.outputs[0], normal.inputs[1])
            graph.links.new(normal.outputs[0], principled.inputs["Normal"])
            rough_tex = graph.nodes.new("ShaderNodeTexImage")
            rough_tex.location = (-921, -714)
            rough_tex.image = bpy.data.images.load(
                str(pbr("pbr", tex + "_rough")), check_existing=True
            )
            rough_tex.image.colorspace_settings.name = "Non-Color"
            variance = graph.nodes.new("ShaderNodeMath")
            variance.operation = "MULTIPLY_ADD"
            variance.inputs[1].default_value = 0.37
            variance.inputs[2].default_value = rough * 0.71
            variance.location = (-475, -669)
            graph.links.new(rough_tex.outputs[0], variance.inputs[0])
            graph.links.new(variance.outputs[0], principled.inputs["Roughness"])
        if tex in (
            "rough_linen",
            "poly_wool_herringbone",
            "wool_boucle",
            "hessian_380",
        ):
            principled.inputs["Sheen Weight"].default_value = 0.245
            principled.inputs["Sheen Roughness"].default_value = 0.572
        bump = graph.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.204
        bump.inputs["Distance"].default_value = 0.006 if tex == "wood_floor" else 0.0034
        bump.location = (-329, -134)
        graph.links.new(t.outputs[0], bump.inputs["Height"])
        if not normal_path.exists():
            graph.links.new(bump.outputs[0], principled.inputs["Normal"])
    materials[name] = m
    return m


def collection(key):
    col = bpy.data.collections.get(key)
    if not col:
        col = bpy.data.collections.new(key)
        scene.collection.children.link(col)
    return col


def build():
    groups = collections.defaultdict(list)
    for area, index, form in forms:
        name = form["material"]
        if index >= 0:
            area = s["instances"][index]["id"]
        groups[area, index, name].append(form)
    print("Creating", len(forms), "forms in", len(groups), "sections.", flush=True)
    sections = []
    total = 0
    arrays = {}
    counts = {}
    for i, ((area, index, name), parts) in enumerate(groups.items()):
        triangles = [list(mesh(part)) for part in parts]
        counts[f"m{i}"] = [len(block) for block in triangles]
        data = np.array([tri for block in triangles for tri in block], np.float32)
        del triangles
        if not np.isfinite(data).all():
            raise ValueError("Invalid geometry")
        rows = data.reshape(-1, 8)
        unique, indices = np.unique(rows, return_inverse=True, axis=0)
        key = f"m{i}"
        arrays[key] = unique
        arrays[key + "_i"] = indices.reshape(-1, 3).astype("uint32")
        sections.append(
            {
                "group": area,
                "index": index,
                "material": name,
                "key": key,
                "triangles": len(data),
            }
        )
        if index < 0 and name.endswith("_welt"):
            sections[-1]["light_from"] = name.removesuffix("_welt")
            if name == "rust_welt":
                sections[-1]["cord_radius"] = 0.0032
        total += len(data)
        # Weld positions, keeping UV seams and explicit normals in the corner domain.
        verts, idx = np.unique(rows[:, :3], return_inverse=True, axis=0)
        me = bpy.data.meshes.new(area + " · " + name)
        me.from_pydata(verts.tolist(), [], idx.reshape(-1, 3).tolist())
        me.materials.append(material(name))
        uv = me.uv_layers.new(name="Surface")
        uv.data.foreach_set("uv", np.ascontiguousarray(rows[:, 6:]).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(data), dtype=bool))
        me.update()
        me.normals_split_custom_set(rows[:, 3:6].tolist())
        ob = bpy.data.objects.new(me.name, me)
        ob["motion_index"] = index
        if name == "sky":
            ob.visible_camera = True
            ob.visible_shadow = False
            ob.visible_diffuse = False
        collection("Static • " + area if index < 0 else "Physics • " + area).objects.link(ob)
        if index >= 0:
            item = s["instances"][index]
            ob.location = item["position"]
            ob.rotation_euler.z = item["yaw"]
    print("Triangles", total, flush=True)
    np.savez(out / "geometry.npz", **arrays)
    (out / "faces.json").write_text(json.dumps(counts))
    (out / "geometry.json").write_text(
        json.dumps(
            {
                "triangles": total,
                "parts": len(forms),
                "sections": sections,
                "fingerprint": s["fingerprint"],
            },
            indent=2,
        )
    )


def light(name, loc, target, energy, size, colour, kind="AREA", height=0):
    data = bpy.data.lights.new(name, type=kind)
    data.energy = energy
    data.color = colour
    ob = bpy.data.objects.new(name, data)
    collection("Lighting").objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if kind == "SUN":
        data.angle = math.radians(size)
    else:
        data.shape = "RECTANGLE" if height else "DISK"
        data.size = size
        if height:
            data.size_y = height
    return ob


def illuminate():
    world = bpy.data.worlds.new("Porcelain sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.694, 0.824, 1, 1)
    bg.inputs[1].default_value = 0.71
    scene.world = world
    from lighting import fixtures

    fixtures(light)


def render(id, eye, aim, lens=22):
    data = bpy.data.cameras.new(id)
    camera = bpy.data.objects.new(id, data)
    collection("Review").objects.link(camera)
    camera.location = eye
    camera.rotation_euler = (Vector(aim) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    data.lens = lens
    data.clip_start = 0.028
    data.clip_end = 200
    scene.camera = camera
    scene.render.resolution_x = args.width
    scene.render.resolution_y = round(args.width * 0.6125)
    if id in args.render or "all" in args.render:
        scene.render.filepath = str(out / (id + ".png"))
        bpy.ops.render.render(write_still=True)
        if args.samples >= 48:
            out_img = bpy.data.images["Render Result"]
            scene.render.image_settings.file_format = "OPEN_EXR"
            scene.render.image_settings.color_depth = "16"
            scene.render.image_settings.exr_codec = "ZIP"
            out_img.save_render(str(out / (id + ".exr")), scene=scene)
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_depth = "8"


def main():
    build()
    illuminate()
    for view in [
        ("salon", (2.16, -1.391, 0.629), (5.84, 2.847, 0.147), 21.5),
        ("seat", (5.977, 0.463, 0.296), (7.24, 2.665, -0.109), 28),
        ("weft", (5.318, 1.552, 0.138), (5.62, 2.924, -0.029), 44),
        ("viewer", (8.388, 3.143, 0.358), (6.563, -1.623, 0.315), 24),
        ("coffee", (7.55, 1.032, 0.17), (6.945, 2.128, -0.361), 47),
        ("rangefinder", (7.327, 1.807, -0.192), (7.437, 2.222, -0.419), 62),
        ("grain", (0.47, -0.515, 0.183), (0.285, -0.059, 0.033), 66),
        ("reading", (3.062, 0.379, 0.219), (4.162, 1.656, -0.17), 32),
        ("binding", (5.995, 0.626, 0.471), (5.327, 1.66, -0.291), 40),
        ("petals", (7.923, 1.019, 0.237), (8.796, 2.069, -0.106), 36),
        ("clock", (14.005, 2.983, 0.022), (13.638, 3.36, -0.171), 48),
        ("touch", (0.197, -0.621, 0.253), (0.024, -0.064, 0.036), 40),
        ("island", (0.022, -1.673, 0.71), (-0.081, 0.551, 0.243), 18.7),
        ("dining", (2.209, 1.03, 0.642), (-0.6, 2.598, 0.156), 20),
        ("lounge", (7.373, -0.989, 0.79), (6.53, 2.512, -0.04), 20),
        ("primary", (13.302, -1.249, 0.791), (15.036, 2.44, 0.041), 20),
        ("library", (5.083, -3.849, 0.732), (6.66, -6.426, 0.114), 18),
        ("bath", (10.632, -1.686, 0.7), (11.343, 0.905, 0.356), 19),
        ("shelf", (6.694, -5.581, 0.369), (7.85, -5.021, 0.438), 41),
        ("keys", (6.725, -5.819, 0.372), (6.865, -6.206, -0.04), 44),
        ("playroom", (8.945, -3.876, 0.62), (10.635, -6.118, -0.081), 19),
        ("entrance", (2.216, -3.778, 0.69), (2.634, -6.639, 0.071), 19),
        ("guest", (13.581, -4.028, 0.718), (15.149, -6.456, 0.101), 19),
        ("fold", (14.129, -4.517, 0.428), (14.805, -5.292, -0.115), 35),
        ("laundry", (0.219, -4.376, 0.761), (-0.871, -6.61, 0.032), 19),
        ("kitchen", (1.624, 1.289, 0.734), (-1.852, 0.066, 0.14), 19),
    ]:
        render(*view)
    if args.blend:
        scene.camera = bpy.data.objects["salon"]
        bpy.ops.file.pack_all()
        for image in bpy.data.images:
            if image.source == "FILE" and image.packed_file:
                name = "//textures/" + Path(image.filepath).name
                image.filepath_raw = "/" * 768
                image.filepath_raw = name
                for packed in image.packed_files:
                    packed.filepath = "/" * 768
                    packed.filepath = name
        for screen in bpy.data.screens:
            for area in screen.areas:
                for space in area.spaces:
                    if space.type == "FILE_BROWSER" and space.params:
                        # Blender stores the file-dialog buffer in each workspace.
                        space.params.directory = b"/" * 256
                        space.params.directory = b"//"
        scene.render.filepath = "/" * 768
        scene.render.filepath = "//renders/"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 96
        bpy.ops.wm.save_as_mainfile(
            filepath=str(out / "Cloud Home.blend"), compress=True, relative_remap=False
        )
    print("CLOUD_HOME_STUDIO_READY")


main()
