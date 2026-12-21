"""Run with the 5.8 Python commandlet. All generated assets are project-local."""

import unreal as u

tools = u.AssetToolsHelpers.get_asset_tools()
editor = u.EditorAssetLibrary
mat = u.MaterialEditingLibrary
folder = "/Game/RobotMaterials"
editor.make_directory(folder)


def asset(name, cls, factory):
    path = folder + "/" + name
    a = (
        editor.load_asset(path)
        if editor.does_asset_exist(path)
        else tools.create_asset(name, folder, cls, factory())
    )
    if not a:
        raise RuntimeError("Cannot create " + name)
    return a


def save(a):
    if not editor.save_loaded_asset(a, False):
        raise RuntimeError("Could not save " + a.get_name())


def create(name, emission=None, lit=True):
    m = asset(name, u.Material, u.MaterialFactoryNew)
    mat.delete_all_material_expressions(m)

    def node(kind, x, y, **props):
        n = mat.create_material_expression(m, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def output(n, prop, pin=""):
        if not mat.connect_material_property(n, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(prop)

    if not lit:
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    if name == "M_Panel":
        m.set_editor_property("two_sided", True)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        default = u.load_asset("/Engine/EngineResources/WhiteSquareTexture")
        if not default:
            raise RuntimeError("Missing engine texture")
        sample = node(
            u.MaterialExpressionTextureSampleParameter2D,
            -450,
            0,
            parameter_name="Dashboard",
            texture=default,
        )
        output(sample, "EMISSIVE_COLOR", "RGB")
        output(sample, "OPACITY_MASK", "A")
    else:
        rgb = node(u.MaterialExpressionVertexColor, -630, -80)
        if lit:
            output(rgb, "BASE_COLOR")
            output(node(u.MaterialExpressionConstant, -180, -150, r=0.39), "ROUGHNESS")
            output(node(u.MaterialExpressionConstant, -180, -240, r=0.21), "METALLIC")
        value = node(u.MaterialExpressionConstant, -630, 200, r=emission)
        multiply = node(u.MaterialExpressionMultiply, -245, 40)
        if not mat.connect_material_expressions(rgb, "", multiply, "A"):
            raise RuntimeError("No color")
        mat.connect_material_expressions(value, "", multiply, "B")
        output(multiply, "EMISSIVE_COLOR")
    m.post_edit_change() if hasattr(m, "post_edit_change") else None
    mat.recompile_material(m)
    save(m)


def input_assets():
    context = asset("IMC_Robot", u.InputMappingContext, u.InputMappingContext_Factory)
    context.set_editor_property("context_description", "PICO Robot controls")
    context.unmap_all()
    descriptions = set()
    expected = {}
    for side in ("Left", "Right"):
        for kind in ("Trigger", "Grip"):
            a = asset("IA_" + side + kind, u.InputAction, u.InputAction_Factory)
            a.set_editor_property("value_type", u.InputActionValueType.AXIS1D)
            # OpenXR requires distinct localized names within each action set.
            a.set_editor_property("action_description", f"{side} controller {kind.lower()}")
            description = str(a.get_editor_property("action_description")).strip()
            if not description or description in descriptions:
                raise RuntimeError("Missing or duplicate OpenXR action name")
            descriptions.add(description)
            save(a)
            key = u.Key()
            expected[a.get_name()] = f"PICO_{side}_{kind}_Axis"
            key.set_editor_property("key_name", expected[a.get_name()])
            context.map_key(a, key)
    bindings = context.get_editor_property("default_key_mappings").get_editor_property("mappings")
    actual = {
        item.get_editor_property("action").get_name(): str(
            item.get_editor_property("key").get_editor_property("key_name")
        )
        for item in bindings
    }
    if actual != expected or len(bindings) != 4:
        raise RuntimeError(f"Incorrect PICO action bindings {actual}")
    save(context)
    u.log("PICO_ROBOT_INPUT " + ", ".join(sorted(descriptions)))


import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from surfaces import render_materials

render_materials(asset)

create("M_Glow", 1.0, False)
create("M_Panel", lit=False)
input_assets()
u.log("PICO_ROBOT_ASSETS_READY")
