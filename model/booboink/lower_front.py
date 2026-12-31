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



# Paired spring-driven bones added to the imported body rig.
JIGGLE_BONES = ("lower_jiggle_L", "lower_jiggle_R")
JIGGLE_TIPS = ("lower_tip_L", "lower_tip_R")


def add_jiggle_rig(body, armature):
    """Add paired secondary-motion bones and blend their weights into the source skin."""
    from mathutils import Vector

    centres = (Vector((0.052, -0.055, 0.785)), Vector((-0.052, -0.055, 0.785)))
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    root = armature.data.edit_bones.new("lower_jiggle_root")
    root.head, root.tail = (0.0, 0.0, 0.79), (0.0, 0.0, 0.84)
    for name, tip_name, centre in zip(JIGGLE_BONES, JIGGLE_TIPS, centres):
        direction = 1.0 if centre.x > 0 else -1.0
        bone = armature.data.edit_bones.new(name)
        bone.head = centre
        bone.tail = centre + Vector((direction * 0.045, 0.0, 0.0))
        bone.parent = root
        tip = armature.data.edit_bones.new(tip_name)
        tip.head = centre + Vector((direction * 0.025, 0.0, 0.0))
        tip.tail = tip.head + Vector((direction * 0.035, 0.0, 0.0))
        tip.parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")

    spring_groups = [body.vertex_groups.new(name=n) for n in (*JIGGLE_BONES, *JIGGLE_TIPS)]
    original_groups = list(body.vertex_groups)[:-4]
    for vertex in body.data.vertices:
        p = vertex.co
        weights = []
        for side in (1.0, -1.0):
            dx = (p.x - side * 0.052) / 0.075
            dz = (p.z - 0.785) / 0.105
            dy = (p.y + 0.055) / 0.085
            weights.append(max(0.0, 1.0 - dx*dx - dz*dz - dy*dy) ** 1.5 * 0.42)
        total = min(0.48, sum(weights))
        if total <= 1e-5:
            continue
        old = []
        for group in original_groups:
            try:
                old.append((group, group.weight(vertex.index)))
            except RuntimeError:
                pass
        old_sum = sum(weight for _, weight in old)
        if old_sum > 1e-8:
            scale = (1.0 - total) / old_sum
            for group, weight in old:
                group.add([vertex.index], weight * scale, "REPLACE")
        for i, weight in enumerate(weights):
            if weight > 1e-5:
                spring_groups[i].add([vertex.index], weight * 0.78, "REPLACE")
                spring_groups[i + 2].add([vertex.index], weight * 0.22, "REPLACE")



def sculpt_lower_front_surface(body):
    """Create a fuller, softer lower-body silhouette with clear non-graphic surface landmarks."""
    import math

    for vertex in body.data.vertices:
        x, y, z = vertex.co

        # The source rig's pelvis is centred near Z=.82 m and the hip joints near
        # X=+/-.09 m. Broaden the pelvic bowl and upper thighs with smooth falloffs.
        pelvis = math.exp(-((z - 0.765) / 0.185) ** 4)
        hip_band = math.exp(-((z - 0.755) / 0.125) ** 4)
        upper_thigh = math.exp(-((z - 0.625) / 0.155) ** 4)
        vertex.co.x *= 1.0 + 0.205 * pelvis + 0.055 * hip_band + 0.125 * upper_thigh

        # Increase soft forward volume through the lower abdomen and pelvic mound.
        front = max(0.0, min(1.0, (-y - 0.015) / 0.105))
        central_fullness = math.exp(-(x / 0.105) ** 2) * math.exp(-((z - 0.755) / 0.105) ** 4)
        lower_abdomen = math.exp(-(x / 0.175) ** 4) * math.exp(-((z - 0.855) / 0.135) ** 4)
        vertex.co.y -= front * (0.016 * pelvis + 0.012 * central_fullness + 0.006 * lower_abdomen)

        # Rounded lateral hip pads blend into the upper thighs rather than forming
        # separate intersecting objects or hard-edged seams.
        for side in (-1.0, 1.0):
            hip_pad = math.exp(-((x - side * 0.145) / 0.070) ** 2)
            hip_pad *= math.exp(-((z - 0.735) / 0.115) ** 4)
            vertex.co.x += side * 0.008 * hip_pad
            if y < -0.035:
                # A shallow, broad inguinal contour helps define the transition
                # between the lower abdomen and each inner thigh.
                fold_x = side * (0.075 + 0.075 * max(0.0, 0.72 - z))
                fold = math.exp(-((x - fold_x) / 0.024) ** 2)
                fold *= math.exp(-((z - 0.690) / 0.060) ** 4)
                vertex.co.y += 0.0032 * fold

        # Soft paired lower-pelvic relief and a restrained midline transition.
        if y < -0.035:
            band = math.exp(-((z - 0.725) / 0.085) ** 4)
            left = math.exp(-((x - 0.032) / 0.026) ** 2)
            right = math.exp(-((x + 0.032) / 0.026) ** 2)
            centre = math.exp(-(x / 0.013) ** 2)
            vertex.co.y -= 0.0075 * band * (left + right)
            vertex.co.y += 0.0035 * band * centre

    body.data.update()
    for polygon in body.data.polygons:
        polygon.use_smooth = True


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

    body.name = "body"
    body.data.name = "lower_front_rigged_skin"
    body.data.materials.clear()
    reference = Path(__file__).resolve().parents[1] / "assets" / "lower-front-reference.jpg"
    material = look.lower_front_skin(reference)
    body.data.materials.append(material)
    look.bake_base_color_to_uv(body, material, resolution=2048)
    for polygon in body.data.polygons:
        polygon.use_smooth = True

    # Improve the lower-body silhouette and surface definition before adding secondary motion.
    sculpt_lower_front_surface(body)
    # Preserve the native skeleton and add paired secondary-motion bones.
    add_jiggle_rig(body, armature)
    # Its pelvis is around Z=0.83 m in Blender; figures.js frames that region in the browser.
    return body
