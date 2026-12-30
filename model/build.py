"""Build every figure in headless Blender: meshes, jiggle rigs, the .glb files in site/, .blend files and stills."""
# Bra garment variants are built as separately named, rig-bound meshes for the browser selector.
# Includes the original velvet Christmas bra plus the five reference-inspired designs.
# Christmas Classic uses a separate brighter satin finish from Original Christmas velvet.
# blender -b --factory-startup -P model/build.py -- [--no-render]
import argparse
import hashlib
import sys
import time
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from booboink import bikini, body, booty, look, rig, shared, lower_front  # noqa: E402

OUT, WEB = ROOT / "out", ROOT / "site"
CORD_BEVEL_RESOLUTION = 3
# characters of a file's sha256 in its address; the deploy in the private repo cuts the same number
ADDRESS_DIGITS = 8
# UV layers: fabric coordinates for the shaders, and simulation coordinates for js/cloth.js
WEAVE, CHART = "weave", "cloth"


def arguments():
    """The options after -- on Blender's command line."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="build both figures")
    ap.add_argument("--step", type=float, default=body.SKIN_STEP, help="grid spacing of the bust's skin, metres")
    ap.add_argument("--samples", type=int, default=look.SAMPLES)
    ap.add_argument("--no-render", action="store_true")
    return ap.parse_args(argv)


def mesh_object(name, verts, faces, material, normals=None):
    """A smooth mesh object in the scene, with its own normals when given."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces.tolist())
    me.shade_smooth()
    if normals is not None:
        me.normals_split_custom_set_from_vertices(normals.tolist())
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def set_color(me, name, rgb):
    """Per-vertex colour attribute; the GLB carries it as COLOR_0."""
    rgba = np.concatenate([rgb, np.ones((len(rgb), 1))], axis=1)
    me.color_attributes.new(name, "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel().tolist())


def set_uv(me, name, uv):
    """Per-vertex coordinates in a new UV layer: the GLB carries the first as TEXCOORD_0 and the next as TEXCOORD_1."""
    loops = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", loops)
    me.uv_layers.new(name=name, do_init=False).data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
    me.uv_layers.active_index = 0


def skin_shade(verts, normals, contacts):
    """Baked shade in folds and where the bikini touches skin."""
    return body.occlusion(verts, normals) * bikini.contact_shade(verts, contacts)


def bust_skin_colour(verts, normals, shade):
    """Bake subtle anatomical colour into the front skin vertex colours (no runtime shader required)."""
    colour = np.repeat(shade[:, None], 3, axis=1)
    front_facing = normals[:, 1] < -0.45
    for side in (1, -1):
        centre = body.breast_centre(side)
        forward, outward, up = body.breast_axes(side)
        apex = centre + forward * body.BREAST_RY
        delta = verts - apex
        radial = np.hypot(delta @ outward, delta @ up)
        # Slightly broader, softer areola and central detail, sampled onto the high-resolution skin grid.
        areola = (1.0 - shared.smoothstep(0.0105, 0.0160, radial)) * front_facing
        centre_detail = (1.0 - shared.smoothstep(0.0032, 0.0060, radial)) * front_facing
        colour *= (1.0 - areola[:, None]) + areola[:, None] * np.array([0.84, 0.60, 0.57])
        colour *= (1.0 - centre_detail[:, None]) + centre_detail[:, None] * np.array([0.88, 0.67, 0.64])
    return np.clip(colour, 0.0, 1.0)


def cup_object(name, side, material):
    """One cup with its fabric coordinates and trim distances, and its corner points."""
    verts, quads, corners, weave, trim, rim = bikini.cup(side)
    ob = mesh_object(name, verts, quads, material)
    set_uv(ob.data, WEAVE, weave)
    set_color(ob.data, "trim", trim)
    solid = ob.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness, solid.offset, solid.use_rim_only = bikini.CUP_THICKNESS, -1.0, True
    return ob, corners, rim


def string_object(name, paths, radii, material):
    """Tubes along the paths, as a mesh so they can carry bone weights."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.use_fill_caps = "3D", bikini.STRING_R, True
    cu.bevel_resolution = CORD_BEVEL_RESOLUTION
    for path, radius in zip(paths, radii):
        sp = cu.splines.new("POLY")
        sp.points.add(len(path) - 1)
        sp.points.foreach_set("co", [c for p in path for c in (*p, 1.0)])
        sp.points.foreach_set("radius", radius.tolist())
    cu.materials.append(material)
    curve = bpy.data.objects.new(name + "_curve", cu)
    bpy.context.scene.collection.objects.link(curve)
    me = bpy.data.meshes.new_from_object(curve.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(curve)
    bpy.data.curves.remove(cu)
    me.name = name
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def nipple_object(side, armature):
    """A small raised skin detail, weighted to the existing breast tip bone for secondary motion."""
    from mathutils import Vector

    centre = body.breast_centre(side)
    forward, _, _ = body.breast_axes(side)
    apex = centre + forward * body.BREAST_RY
    # Project the analytic apex onto the blended skin surface before placing the detail.
    for _ in range(8):
        point = apex.reshape(1, 3)
        apex -= body.sdf(point, "skin")[0] * body.grad(point, "skin")[0]
    normal = body.grad(apex.reshape(1, 3), "skin")[0]
    rotation = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(normal.tolist()))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1.0, location=(0, 0, 0))
    nipple = bpy.context.object
    nipple.name = "nipple_L" if side > 0 else "nipple_R"
    # Flatten the cap into the surface; the base is buried slightly so it blends into the skin.
    radius = 0.0046
    depth = 0.0026
    for vertex in nipple.data.vertices:
        local = Vector((vertex.co.x * radius, vertex.co.y * radius, vertex.co.z * depth))
        vertex.co = rotation @ local + Vector(apex.tolist()) + Vector(normal.tolist()) * 0.0004
    nipple.data.materials.append(look.skin())
    nipple.data.shade_smooth()
    tint = np.tile(np.array([0.84, 0.60, 0.57]), (len(nipple.data.vertices), 1))
    set_color(nipple.data, "skin_detail", tint)
    rig.bind(nipple, armature)
    return nipple



def bra_material(name, colour, roughness=0.42, sheen=0.32):
    """A distinct fabric finish for one selectable bra design."""
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*colour, 1.0)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Sheen Weight"].default_value = sheen
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1450.0
    noise.inputs["Detail"].default_value = 2.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.00008
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def assemble_original_christmas_bra(armature):
    """Recreate the original repository's cup-and-tie bikini geometry as a separate selectable garment."""
    # Preserve the original cup-and-tie silhouette, but give it the deep matte velvet
    # finish of the repository's festive outfit so it is visibly distinct from satin Classic.
    fabric = bra_material("bra_original_christmas_velvet", (0.34, 0.006, 0.022), 0.84, 0.12)
    left, left_corners, left_rim = cup_object("bra_original_christmas_cup_left", 1, fabric)
    right, right_corners, right_rim = cup_object("bra_original_christmas_cup_right", -1, fabric)
    ties, bands = bikini.strings(left_corners, right_corners)
    tie_cords = string_object("bra_original_christmas_ties", ties,
                              bikini.string_radii(ties, bikini.CENTRE_TIE), fabric)
    band_cords = string_object("bra_original_christmas_bands", bands,
                               bikini.string_radii(bands), fabric)
    for ob in (left, right):
        rig.bind(ob, armature)
    rig.bind(tie_cords, armature, ties, free=bikini.CENTRE_TIE)
    rig.bind(band_cords, armature, bands)


def assemble_bras(armature):
    """Build selectable, rig-bound garment sets; the browser selects one without touching the skin."""
    assemble_original_christmas_bra(armature)
    designs = (
        ("red", (0.48, 0.012, 0.035), 0.30, 0.42),
        ("black", (0.012, 0.010, 0.016), 0.48, 0.28),
        ("teal", (0.008, 0.24, 0.22), 0.34, 0.38),
        ("pink", (0.96, 0.55, 0.66), 0.62, 0.20),
        ("lavender", (0.69, 0.61, 0.82), 0.68, 0.18),
        ("christmas", (0.68, 0.018, 0.045), 0.22, 0.62),
    )
    for name, colour, roughness, sheen in designs:
        fabric = bra_material("bra_" + name, colour, roughness, sheen)
        cups = []
        for side, suffix in ((1, "L"), (-1, "R")):
            verts, faces, corners, weave, trim, rim = bikini.cup(side)
            # The cup surface is a real fitted mesh, offset just above the skin.
            ob = mesh_object("bra_" + name + "_cup_" + suffix, verts, faces, fabric)
            solid = ob.modifiers.new("fabric thickness", "SOLIDIFY")
            solid.thickness, solid.offset, solid.use_rim_only = 0.0012, -0.4, False
            rig.bind(ob, armature)
            cups.append((corners, rim))
        left, right = cups[0][0], cups[1][0]
        ties, bands = bikini.strings(left, right)
        # Every design gets its own sewn straps and under-band, not a flat image overlay.
        paths = ties + bands
        cords = string_object("bra_" + name + "_straps", paths,
                              bikini.string_radii(paths, bikini.CENTRE_TIE), fabric)
        rig.bind(cords, armature, paths, bikini.CENTRE_TIE)
        if name == "christmas":
            # Classic festive red cups with soft ivory shoulder straps and lower band.
            ivory = bra_material("bra_christmas_ivory", (0.94, 0.86, 0.73), 0.78, 0.22)
            festive_paths = [paths[1], paths[2], paths[3], paths[4]]
            trim = string_object("bra_christmas_ivory_trim", festive_paths,
                                 bikini.string_radii(festive_paths), ivory)
            rig.bind(trim, armature, festive_paths, None)
            # A small gold centre charm completes the original festive look.
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.003,
                                                  location=(0.0, body.front(-0.015), -0.015))
            charm = bpy.context.object
            charm.name = "bra_christmas_charm"
            charm.scale = (0.72, 0.35, 1.0)
            charm.data.materials.append(bra_material("bra_christmas_gold", (0.83, 0.48, 0.08), 0.24, 0.55))
            rig.bind(charm, armature)
        # The red reference is a harness: add crossing front straps and a lower centre drop.
        if name == "red":
            extra = [
                bikini.lay(bikini.line(left["apex"], right["inner"], 34)),
                bikini.lay(bikini.line(right["apex"], left["inner"], 34)),
                bikini.lay(bikini.line((0.0, body.front(-0.02), -0.02),
                                       (0.0, body.front(-0.125), -0.125), 28)),
            ]
            harness = string_object("bra_red_harness", extra,
                                    [np.ones(len(p)) for p in extra], fabric)
            rig.bind(harness, armature, extra, None)


def assemble_bust(step):
    """Skin-only bust, retaining the original surface, armature and jiggle weights."""
    t0 = time.time()
    verts, faces = body.mesh(step)
    normals = body.grad(verts, "skin")
    shade = body.occlusion(verts, normals)
    colour = bust_skin_colour(verts, normals, shade)
    print(f"body {len(verts)} verts {len(faces)} quads {time.time() - t0:.1f} s")
    skin = mesh_object("body", verts, faces, look.skin(), normals)
    set_color(skin.data, "skin_detail", colour)
    armature = rig.armature()
    rig.bind(skin, armature)
    nipple_object(1, armature)
    nipple_object(-1, armature)
    assemble_bras(armature)


def booty_skin_colour(verts, shade):
    """Bake restrained cavity-style definition into the rear skin vertex colours."""
    x = np.abs(verts[:, 0]) * 1000.0
    z = verts[:, 2] * 1000.0
    depth = -verts[:, 1] * 1000.0

    def bell(value):
        return np.exp(-(value * value))

    # A soft central recess, fading naturally into the upper back and lower cleft.
    cleft = 0.075 * bell(x / 5.5) * shared.smoothstep(68.0, 34.0, z)
    cleft *= shared.smoothstep(-48.0, -22.0, z)
    # Gentle contact shadow beneath each cheek; avoid a hard drawn-on crease.
    fold = 0.065 * bell((z + 103.0) / 11.0) * shared.smoothstep(24.0, 42.0, x)
    fold *= shared.smoothstep(150.0, 118.0, depth)
    # Low-amplitude broad shading reinforces roundness without black outlines.
    underside = 0.035 * bell((z + 132.0) / 30.0) * shared.smoothstep(18.0, 48.0, x)
    cavity = np.clip(cleft + fold + underside, 0.0, 0.16)
    base = np.repeat(shade[:, None], 3, axis=1)
    return np.clip(base * (1.0 - cavity[:, None]), 0.0, 1.0)


def assemble_booty():
    """Skin-only rear figure, retaining the original surface and jiggle rig."""
    armature = booty.skeleton()
    skin_verts, skin_faces, shade, shares = booty.skin([])
    skin = mesh_object("body", skin_verts * booty.MM, skin_faces, look.skin())
    set_color(skin.data, "occlusion", booty_skin_colour(skin_verts, shade))
    shared.bind(skin, armature, booty.JOINTS, shares)


def assemble_lower_front():
    """Standalone clinical lower-front anatomical figure."""
    lower_front.assemble()


def export(path):
    """Write the scene as a .glb and print the address the page must ask for."""
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=True,
                              export_skins=True, export_animations=False, export_cameras=False, export_lights=False,
                              export_vertex_color="ACTIVE", export_active_vertex_color_when_no_material=True)
    version = hashlib.sha256(path.read_bytes()).hexdigest()[:ADDRESS_DIGITS]
    print("glb", path, f"{path.stat().st_size / 1e6:.1f} MB, address in site/js/figures.js: {path.name}?v={version}")


def main():
    """Assemble, export and save each figure in turn, then render its stills unless told not to."""
    args = arguments()
    OUT.mkdir(exist_ok=True)
    WEB.mkdir(exist_ok=True)
    figures = (("booboink", OUT, lambda: assemble_bust(args.step), {}),
               ("booty", OUT / "booty", assemble_booty,
                {"target": booty.STILL_TARGET, "lens": booty.STILL_LENS_MM}),
               ("lower-front", OUT / "lower-front", assemble_lower_front, {}))
    for name, folder, assemble, framing in figures:
        folder.mkdir(exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assemble()
        export(WEB / f"{name}.glb")
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"{name}.blend"))
        if not args.no_render:
            for path in look.stills(folder, args.samples, **framing):
                print("render", path)


if __name__ == "__main__":
    main()
