"""Front-facing lower torso and neutral clinical external pelvic anatomy, in metres.

The silhouette is one smooth implicit surface (Blender metaballs), not a pile of
intersecting spheres. Front faces -Y; +Z is upward, matching the bust figure.
"""
import bpy
from mathutils import Vector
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
    """Create a continuous, anatomically proportioned frontal lower-body study."""
    skin = look.skin()
    body = make_body(skin)

    # Slightly warmer, subtle tissue tint for readable clinical surface transitions.
    tissue = bpy.data.materials.new("external_anatomy_tone")
    tissue.diffuse_color = (0.49, 0.25, 0.20, 1.0)
    tissue.use_nodes = True
    bsdf = next(node for node in tissue.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.34, 0.105, 0.082, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.52
    bsdf.inputs["Subsurface Weight"].default_value = 0.12

    # The vulva is arranged superior-to-inferior: clitoral hood, labial folds,
    # vestibule, urethral meatus and vaginal introitus. All details are modest
    # in scale and anatomically nested within the outer labia.
    ellipsoid("mons_pubis_contour", (0.0, -0.086, -0.092),
              (0.060, 0.012, 0.035), skin, 64, 40)

    # Outer labia majora: paired elongated soft folds, angled slightly outward
    # superiorly and tapering toward the posterior commissure.
    for side, label in ((1, "L"), (-1, "R")):
        ellipsoid("labia_majora_" + label,
                  (side * 0.025, -0.091, -0.143),
                  (0.021, 0.012, 0.055), skin, 56, 40)

    # Inner labia minora are narrower, thinner folds inside the outer folds.
    for side, label in ((1, "L"), (-1, "R")):
        fold_curve("labia_minora_" + label, [
            (side * 0.006, -0.104, -0.104),
            (side * 0.012, -0.107, -0.125),
            (side * 0.010, -0.108, -0.151),
            (side * 0.004, -0.105, -0.171),
        ], 0.0042, tissue)

    # Clitoral hood at the anterior/superior meeting of the labia minora.
    ellipsoid("clitoral_hood", (0.0, -0.105, -0.105),
              (0.010, 0.006, 0.009), tissue, 40, 28)

    # A shallow vestibular recess and the two small anatomical landmarks below
    # the clitoral hood; represented as low-relief forms for a neutral study.
    ellipsoid("urethral_meatus_detail", (0.0, -0.109, -0.132),
              (0.0028, 0.0018, 0.0022), tissue, 24, 16)
    ellipsoid("vaginal_introitus_contour", (0.0, -0.106, -0.154),
              (0.008, 0.003, 0.011), tissue, 40, 28)

    # Fine inguinal transitions help the abdominal wall read as a pelvis,
    # instead of two isolated hip spheres.
    for side, label in ((1, "L"), (-1, "R")):
        fold_curve("inguinal_crease_" + label, [
            (side * 0.035, -0.063, -0.030),
            (side * 0.078, -0.064, -0.067),
            (side * 0.125, -0.050, -0.094),
        ], 0.0015, skin)

    return body
