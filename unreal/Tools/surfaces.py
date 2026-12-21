"""Generate UE assets in a clean clone. Only source images and shader code live in Git."""

import json
from pathlib import Path

from material_inputs import plan

import unreal as u

mat = u.MaterialEditingLibrary
editor = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
root = Path(__file__).resolve().parents[2]


def save(a):
    if not editor.save_loaded_asset(a, False):
        raise RuntimeError(a.get_path_name())


def textures():
    to_import = []
    catalog = json.loads((root / "host/pico_robot/worlds.json").read_text())
    sources, defaults = plan(root / "scenes", catalog)
    for dest, spec in sources.items():
        file = spec.path
        folder = dest.rsplit("/", 1)[0]
        editor.make_directory(folder)
        package = root / "unreal/Content" / (dest[6:] + ".uasset")
        rules = file.parent.parent / "materials.json"
        modified = max(file.stat().st_mtime, rules.stat().st_mtime if rules.exists() else 0)
        if package.exists() and package.stat().st_mtime > modified:
            continue
        t = u.AssetImportTask()
        for k, v in {
            "filename": str(file),
            "destination_path": folder,
            "automated": True,
            "replace_existing": True,
            "replace_existing_settings": True,
            "save": False,
        }.items():
            t.set_editor_property(k, v)
        to_import.append(t)
    if to_import:
        tools.import_asset_tasks(to_import)
    resources = {}
    for path, spec in sources.items():
        t = editor.load_asset(path)
        if not t:
            raise RuntimeError("Texture missing " + path)
        flags = {"srgb": not (spec.mask or spec.normal), "never_stream": True}
        # A non-power-of-two source can otherwise ship with only mip 0.
        if spec.resize:
            flags.update(
                power_of_two_mode=u.TexturePowerOfTwoSetting.RESIZE_TO_SPECIFIC_RESOLUTION,
                resize_during_build_x=spec.resize[0],
                resize_during_build_y=spec.resize[1],
                mip_gen_settings=u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,
            )
        if spec.normal:
            flags.update(
                compression_settings=u.TextureCompressionSettings.TC_NORMALMAP,
                flip_green_channel=True,
            )
        elif spec.mask:
            flags.update(compression_settings=u.TextureCompressionSettings.TC_MASKS)
        else:
            flags.update(compression_settings=u.TextureCompressionSettings.TC_DEFAULT)
        flags["address_x"] = u.TextureAddress.TA_CLAMP if spec.clamp_x else u.TextureAddress.TA_WRAP
        flags["address_y"] = u.TextureAddress.TA_CLAMP if spec.clamp_y else u.TextureAddress.TA_WRAP
        for k, v in flags.items():
            if t.get_editor_property(k) != v:
                t.set_editor_property(k, v)
        if not editor.save_loaded_asset(t, True) and not editor.does_asset_exist(path):
            raise RuntimeError(path)
        resources[path] = t
    return {key: resources[path] for key, path in defaults.items()}


def surface(assets, asset, name, mode):
    m = asset(name, u.Material, u.MaterialFactoryNew)
    mat.delete_all_material_expressions(m)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", False)
    if mode == "shadow":
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
    inputs = {}

    def node(kind, x, y, **attrs):
        expr = mat.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in attrs.items():
            expr.set_editor_property(k, v)
        return expr

    def add(key, kind, pin="", **attrs):
        expr = node(kind, -1060, (len(inputs) - 5) * 180, **attrs)
        inputs[key] = (expr, pin)
        return expr

    def connect(a, ap, b, bp):
        if not mat.connect_material_expressions(a, ap, b, bp):
            raise RuntimeError("Cannot link " + bp)

    def output(n, prop, pin=""):
        if not mat.connect_material_property(n, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(prop)

    def parameter(key, v):
        add(key, "VectorParameter", parameter_name=key, default_value=u.LinearColor(*v))

    def sample(key, tex, pin="RGB", kind="COLOR"):
        return add(
            key,
            "TextureSampleParameter2D",
            pin,
            parameter_name=key,
            texture=assets[tex],
            sampler_type=getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + kind),
        )

    def coordinates(index, y, profile=None):
        # Both pairs are present in the standard procedural vertex layout.
        # Interpolate only after recovering the original coordinates. Doing
        # this per vertex preserves implicit texture gradients and mip choice.
        high = node("TextureCoordinate", -2250, y, coordinate_index=index)
        low = node("TextureCoordinate", -2250, y + 160, coordinate_index=index + 2)
        scale = node("Multiply", -2010, y + 160, const_b=1.0 / 1024)
        connect(low, "", scale, "A")
        if profile is not None:
            connect(profile, "A", scale, "B")
        full = node("Add", -1770, y)
        connect(high, "", full, "A")
        connect(scale, "", full, "B")
        result = node("VertexInterpolator", -1510, y)
        connect(full, "", result, "")
        return result

    def shader(text, prop, channels=3):
        args = []
        for k in inputs:
            inp = u.CustomInput()
            inp.set_editor_property("input_name", k)
            args.append(inp)
        n = node(
            "Custom",
            -460,
            0,
            inputs=args,
            output_type=getattr(u.CustomMaterialOutputType, "CMOT_FLOAT" + str(channels)),
            description=name,
            code=text,
        )
        for k, (expr, pin) in inputs.items():
            connect(expr, pin, n, k)
        output(n, prop)

    color = add("Tint", "VertexColor")
    inputs["AlphaValue"] = (color, "A")
    if mode == "shadow":
        output(node("Constant", -360, -740, r=0.0), "EMISSIVE_COLOR")
        add("Tex", "TextureCoordinate")
        add("Gradient", "TextureCoordinate", coordinate_index=2)
        if "supports" in assets:
            footprint = sample("Footprints", "supports", "RGB", "MASKS")
            coord = node("TextureCoordinate", -1300, -820, coordinate_index=1)
            connect(coord, "", footprint, "UVs")
        else:
            add("Footprints", "Constant3Vector")
        shader(
            """
            float2 p=abs(2*Tex.xy-1);
            float2 b=max(p-.399,0.0);
            float d=lerp(length(p),.399+length(b),Tint.r);
            float inner=lerp(.24,.376,Tint.r)*(1.0-Tint.g);
            float penumbra=lerp(.735,.97,Tint.g);
            float core=1-smoothstep(inner,penumbra,d);
            float broad=saturate(1.0-dot(p,p));
            float analytic=.73*core+.27*broad*broad;
            float directional=dot(Footprints.rb-Footprints.gg,Gradient.xy);
            float contact=saturate((Footprints.g + directional)*1.17);
            return AlphaValue*lerp(analytic,contact,Tint.b);
        """,
            "OPACITY",
            1,
        )
    elif mode == "emitter":
        sample("Diffuse", "colour")
        add("Power", "ScalarParameter", parameter_name="Power", default_value=3.9)
        shader(
            "float3 y=Diffuse.rgb*Power*pow(max(Tint.rgb,0.0),2.2);return saturate(y/(1.0+y)*1.15);",
            "EMISSIVE_COLOR",
        )
    else:
        if mode == "robot":
            add("Coating", "TextureCoordinate")
            add("GlowLevel", "TextureCoordinate", coordinate_index=1)
        else:
            parameter("SurfaceProfile", (0.0, 0.0, 0.0, 0.0))
            grain = coordinates(0, -600, inputs["SurfaceProfile"][0])
            diffuse = sample("Diffuse", "colour")
            connect(grain, "", diffuse, "UVs")
            parameter("ScaleRGB", (1.0, 1.0, 1.0, 1.0))
            add("Bias", "ScalarParameter", parameter_name="Bias", default_value=0.0)
            add("Features", "TextureCoordinate", coordinate_index=2)
            if "normal" in assets:
                normal = sample("Detail", "normal", "RGB", "NORMAL")
                connect(grain, "", normal, "UVs")
                transform = node("Transform", -640, 90)
                connect(normal, "RGB", transform, "")
                inputs["Detail"] = (transform, "")
                rough = sample("Microsurface", "rough", "R", "MASKS")
                connect(grain, "", rough, "UVs")
            else:
                add("Detail", "Constant3Vector")
                add("Microsurface", "Constant", r=0.5)
        if mode == "architecture":
            irradiance = sample("Transport", "irradiance")
            connect(coordinates(1, -1070), "", irradiance, "UVs")
        if mode in ("robot", "item"):
            for i, key in enumerate(("Ambient", "AlongX", "AlongY", "AlongZ", "SunVector")):
                add(
                    key,
                    "VectorParameter",
                    parameter_name=key,
                    default_value=u.LinearColor(0.0, 0.0, 0.0, 0.0),
                    use_custom_primitive_data=True,
                    primitive_data_index=4 * i,
                )
        if mode == "item":
            add("Cavity", "TextureCoordinate", coordinate_index=1)
            add("BodyXY", "TextureCoordinate", coordinate_index=3)
            plane = add(
                "Plane",
                "VectorParameter",
                parameter_name="Plane",
                default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0),
                use_custom_primitive_data=True,
                primitive_data_index=20,
            )
            inputs["HeightOffset"] = (plane, "A")
        add("VWorld", "CameraVectorWS")
        add("NWorld", "PixelNormalWS")
        add(
            "Interior",
            "TextureObjectParameter",
            parameter_name="Interior",
            texture=assets["interior"],
        )
        parameter("Room", (1.0, 0.0, 1.0, 1.0))
        code = (Path(__file__).parent / "surface.hlsl").read_text()
        shader("#define PR_" + mode.upper() + " 1\n" + code, "EMISSIVE_COLOR")
    mat.recompile_material(m)
    save(m)


def render_materials(asset):
    resources = textures()
    for name, mode in (
        ("M_Shell", "architecture"),
        ("M_Object", "item"),
        ("M_Rig", "robot"),
        ("M_Source", "emitter"),
        ("M_Occlusion", "shadow"),
    ):
        surface(resources, asset, name, mode)
