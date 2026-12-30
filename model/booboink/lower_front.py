"""Front-facing lower torso and neutral clinical external pelvic anatomy, in metres.

The silhouette is one smooth implicit surface (Blender metaballs), not a pile of
intersecting spheres. Front faces -Y; +Z is upward, matching the bust figure.
"""
import bpy
from pathlib import Path
from . import look


def make_body(material):
    """Blend waist, abdomen, pelvis and thighs into one continuous skin surface."""
    data = bpy.data.metaballs.new("lower_front_continuous_skin")
    data.resolution = 0.004
    data.render_resolution = 0.002
    data.threshold = 0.68
    obj = bpy.data.objects.new("body", data)
    bpy.context.scene.collection.objects.link(obj)

    # Each ellipsoid contributes to a single implicit field. The overlaps are
    # deliberately broad so the waist, iliac flanks and inner thighs flow together.
    parts = [
        ((0.000, 0.010, 0.115), (0.151, 0.073, 0.178)),  # lower abdominal wall
        ((0.000, 0.014, -0.010), (0.171, 0.088, 0.137)), # pelvic bowl
        ((0.112, 0.014, -0.055), (0.092, 0.086, 0.150)), # left iliac flank
        ((-0.112, 0.014, -0.055), (0.092, 0.086, 0.150)),# right iliac flank
        ((0.094, 0.022, -0.195), (0.082, 0.086, 0.166)), # left proximal thigh
        ((-0.094, 0.022, -0.195), (0.082, 0.086, 0.166)),# right proximal thigh
        ((0.000, -0.036, -0.060), (0.084, 0.061, 0.080)),# lower abdominal/pubic transition
        ((0.000, -0.060, -0.105), (0.067, 0.032, 0.046)),# mons pubis, blended into pelvis
    ]
    for centre, radii in parts:
        e = data.elements.new()
        e.type = "ELLIPSOID"
        e.co = centre
        e.radius = 1.0
        e.size_x, e.size_y, e.size_z = radii

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    obj.name = "body"
    obj.data.name = "lower_front_welded_skin"
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def ellipsoid(name, centre, radii, material, segments=48, rings=32):
    """A softly shaped anatomical detail, kept low-profile against the skin."""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, radius=1.0, location=centre
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def fold_curve(name, points, bevel, material):
    """A smooth tapered curve used for a natural skin fold, not a hard-edged tube."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 16
    curve.bevel_depth = bevel
    curve.bevel_resolution = 5
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co in zip(spline.bezier_points, points):
        point.co = co
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    curve.materials.append(material)
    return obj


def assemble():
    """Import the supplied full-body rig and use its UV-mapped skin as the lower-front figure.

    The browser frames the pelvis and proximal thighs; the complete skinned mesh remains
    intact so the view is a real continuous body surface rather than a cropped 2D plate.
    """
    source = Path(__file__).resolve().parents[1] / "assets" / "base-female.glb"
    if not source.is_file():
        raise FileNotFoundError(f"Missing rigged lower-front source: {source}")

    bpy.ops.import_scene.gltf(filepath=str(source))
    body = bpy.data.objects.get("base_female_body")
    armature = bpy.data.objects.get("base_female_body.rig")
    if body is None or body.type != "MESH":
        raise RuntimeError("The source GLB has no base_female_body mesh")
    if armature is None or armature.type != "ARMATURE":
        raise RuntimeError("The source GLB has no base_female_body.rig armature")
    if not any(mod.type == "ARMATURE" and mod.object == armature for mod in body.modifiers):
        raise RuntimeError("The source body mesh is not bound to its imported armature")
    if not body.data.uv_layers:
        raise RuntimeError("The source body mesh has no UV map")

    # Discard importer helper primitives and the separate high-poly head detail.
    # Keep only the main skinned body and its actual armature.
    keep = {body, armature}
    for obj in list(bpy.context.scene.objects):
        if obj not in keep:
            bpy.data.objects.remove(obj, do_unlink=True)

    # The source rig faces Blender -Y, while the browser's portrait camera looks
    # down +Z. Rotate mesh and armature together so the anatomical front faces the camera.
    from math import radians
    body.rotation_euler.x = radians(-90.0)
    armature.rotation_euler.x = radians(-90.0)

    body.name = "body"
    body.data.name = "lower_front_rigged_skin"
    body.data.materials.clear()
    body.data.materials.append(look.skin())
    for polygon in body.data.polygons:
        polygon.use_smooth = True

    # Preserve the source's native transforms, UVs, vertex groups and armature modifier.
    # Its pelvis is around Z=0.83 m in Blender; figures.js frames that region in the browser.
    return body
