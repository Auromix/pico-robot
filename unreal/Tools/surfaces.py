"""Generate UE assets in a clean clone. Only source images and shader code live in Git."""

from pathlib import Path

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
    sources = {}
    for file in sorted((root / "scenes").glob("*/*/*")):
        if file.parent.name not in ("pbr", "textures") or file.suffix not in (".jpg", ".png"):
            continue
        folder = "/Game/EnvironmentTextures/" + file.parent.parent.name
        editor.make_directory(folder)
        dest = folder + "/" + file.stem
        sources[dest] = file
        package = root / "unreal/Content" / (dest[6:] + ".uasset")
        if package.exists() and package.stat().st_mtime > file.stat().st_mtime:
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
    # Use the first installed complete material set for graph defaults only.
    # Each room then binds textures from its own directory at runtime.
    fallback = next((p.parent.parent.name for p in sources.values() if p.stem == "interior"), None)
    for path, src in sources.items():
        t = editor.load_asset(path)
        if not t:
            raise RuntimeError("Texture missing " + path)
        normal = src.stem.endswith("_normal")
        rough = src.stem.endswith("_rough") or src.stem == "supports"
        flags = {"srgb": not (rough or normal), "never_stream": True}
        # Preserve the entire fabric repeat. A non-power-of-two source can
        # otherwise ship with only mip 0 and shimmer on the far side of a room.
        if src.stem.removesuffix("_normal").removesuffix("_rough") in (
            "poly_wool_herringbone",
            "rough_linen",
            "wool_boucle",
        ):
            flags.update(
                power_of_two_mode=u.TexturePowerOfTwoSetting.RESIZE_TO_SPECIFIC_RESOLUTION,
                resize_during_build_x=1024,
                resize_during_build_y=1024,
                mip_gen_settings=u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,
            )
        if normal:
            flags.update(
                compression_settings=u.TextureCompressionSettings.TC_NORMALMAP,
                flip_green_channel=True,
            )
        elif rough:
            flags.update(compression_settings=u.TextureCompressionSettings.TC_MASKS)
        else:
            flags.update(compression_settings=u.TextureCompressionSettings.TC_DEFAULT)
        if src.stem in ("irradiance", "print", "art", "bindery", "dressing", "supports"):
            flags.update(address_x=u.TextureAddress.TA_CLAMP, address_y=u.TextureAddress.TA_CLAMP)
        if src.stem == "interior":
            flags.update(address_y=u.TextureAddress.TA_CLAMP)
        for k, v in flags.items():
            if t.get_editor_property(k) != v:
                t.set_editor_property(k, v)
        if not editor.save_loaded_asset(t, True) and not editor.does_asset_exist(path):
            raise RuntimeError(path)
        if src.parent.parent.name == fallback or src.stem not in resources:
            resources[src.stem] = t
    return resources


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
        footprint = sample("Footprints", "wood_floor_rough", "R", "MASKS")
        connect(node("TextureCoordinate", -1300, -820, coordinate_index=1), "", footprint, "UVs")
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
            float contact=saturate(Footprints*1.07);
            return AlphaValue*lerp(analytic,contact,Tint.b);
        """,
            "OPACITY",
            1,
        )
    elif mode == "emitter":
        sample("Diffuse", "sky")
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
            sample("Diffuse", "wood_floor")
            parameter("ScaleRGB", (1.0, 1.0, 1.0, 1.0))
            add("Bias", "ScalarParameter", parameter_name="Bias", default_value=0.0)
            add("Features", "TextureCoordinate", coordinate_index=2)
            normal = sample("Detail", "wood_floor_normal", "RGB", "NORMAL")
            transform = node("Transform", -640, 90)
            connect(normal, "RGB", transform, "")
            inputs["Detail"] = (transform, "")
            sample("Microsurface", "wood_floor_rough", "R", "MASKS")
        if mode == "architecture":
            irradiance = sample("Transport", "irradiance")
            connect(
                node("TextureCoordinate", -1300, -880, coordinate_index=1), "", irradiance, "UVs"
            )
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
