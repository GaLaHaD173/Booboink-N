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

    centres = (Vector((0.052, -0.115, 0.785)), Vector((-0.052, -0.115, 0.785)))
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
            dx = (p.x - side * 0.052) / 0.090
            dz = (p.z - 0.785) / 0.135
            # Reach the front skin surface as well as the deeper pelvic vertices.
            dy = (p.y + 0.115) / 0.155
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
    """Shape a fuller lower torso with broad, soft, non-graphic anatomical transitions."""
    import math

    for vertex in body.data.vertices:
        x, y, z = vertex.co

        # Smoothly widen the pelvic bowl, outer hips and upper thighs.
        pelvis = math.exp(-((z - 0.765) / 0.185) ** 4)
        hip_band = math.exp(-((z - 0.755) / 0.125) ** 4)
        upper_thigh = math.exp(-((z - 0.625) / 0.155) ** 4)
        vertex.co.x *= 1.0 + 0.265 * pelvis + 0.075 * hip_band + 0.165 * upper_thigh

        # Add a rounder lower-abdominal and front-pelvic profile.
        front = max(0.0, min(1.0, (-y - 0.012) / 0.105))
        central = math.exp(-(x / 0.112) ** 2) * math.exp(-((z - 0.755) / 0.105) ** 4)
        abdomen = math.exp(-(x / 0.180) ** 4) * math.exp(-((z - 0.855) / 0.135) ** 4)
        vertex.co.y -= front * (0.020 * pelvis + 0.018 * central + 0.008 * abdomen)

        # Fullness on the outer hip rolls off into the thigh with no separate intersecting parts.
        for side in (-1.0, 1.0):
            hip_pad = math.exp(-((x - side * 0.145) / 0.073) ** 2)
            hip_pad *= math.exp(-((z - 0.735) / 0.118) ** 4)
            vertex.co.x += side * 0.012 * hip_pad

            # A shallow inguinal transition helps separate the lower abdomen from each thigh.
            if y < -0.035:
                fold_x = side * (0.075 + 0.075 * max(0.0, 0.72 - z))
                fold = math.exp(-((x - fold_x) / 0.025) ** 2)
                fold *= math.exp(-((z - 0.690) / 0.060) ** 4)
                vertex.co.y += 0.0038 * fold

        # Paired low-relief contours, smoothly blended into the body surface.
        if y < -0.035:
            band = math.exp(-((z - 0.725) / 0.075) ** 4)
            left = math.exp(-((x - 0.036) / 0.026) ** 2)
            right = math.exp(-((x + 0.036) / 0.026) ** 2)
            centre = math.exp(-(x / 0.010) ** 2)
            vertex.co.y -= 0.0140 * band * (left + right)
            vertex.co.y += 0.0070 * band * centre

        # A small recessed navel with a soft raised rim, sculpted into the abdomen.
        # The source model's navel sits near z=1.00 m; only the front-facing surface is affected.
        navel_front = max(0.0, min(1.0, (-y - 0.015) / 0.075))
        navel_r = math.sqrt((x / 0.0125) ** 2 + ((z - 1.005) / 0.0090) ** 2)
        dimple = 0.0026 * math.exp(-((navel_r / 0.72) ** 2))
        rim = 0.0010 * math.exp(-(((navel_r - 1.12) / 0.34) ** 2))
        vertex.co.y += navel_front * (dimple - rim)

    body.data.update()
    for polygon in body.data.polygons:
        polygon.use_smooth = True



def add_matching_bottoms(body, armature):
    """Generate fitted, continuous cloth panels by sampling the skinned body surface (not jagged face subsets)."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector

    depsgraph = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body, depsgraph)
    # Match the selectable bra palette and finish: clean, solid-colour fabric variants.
    styles = (
        ("red", (0.48, 0.012, 0.035, 1.0), "brief"),
        ("black", (0.012, 0.010, 0.016, 1.0), "brief"),
        ("teal", (0.008, 0.24, 0.22, 1.0), "brief"),
        ("pink", (0.96, 0.55, 0.66, 1.0), "brief"),
        ("lavender", (0.69, 0.61, 0.82, 1.0), "brief"),
        ("christmas", (0.68, 0.018, 0.045, 1.0), "brief"),
    )
    rows, columns = 54, 48
    z_bottom, z_top = 0.655, 0.825
    for name, colour, cut in styles:
        verts, faces, weights_from = [], [], []
        for row in range(rows + 1):
            v = row / rows
            for col in range(columns + 1):
                u = (col / columns) * 2.0 - 1.0
                # Tailored brief silhouette: narrow centre gusset, curved leg openings,
                # and a gently dipped waistline instead of a rectangular/trapezoid sheet.
                if cut == "string":
                    half_width = 0.020 + 0.105 * (v ** 0.90)
                else:
                    half_width = 0.028 + 0.112 * (v ** 0.92)
                x = half_width * u
                z = z_bottom + (z_top - z_bottom) * v
                z += 0.042 * (1.0 - v) * (abs(u) ** 1.65)
                z -= 0.010 * (v ** 5) * (u ** 2)
                hit, normal, face_index, distance = bvh.ray_cast(
                    Vector((x, -1.0, z)), Vector((0.0, 1.0, 0.0)), 2.0
                )
                if hit is None:
                    # At the inner-thigh gap a straight front-to-back ray can miss.
                    # Use the nearest body surface there so the continuous fabric
                    # panel bridges the gap instead of aborting the entire GLB build.
                    nearest_hit, nearest_normal, nearest_face, nearest_distance = bvh.find_nearest(
                        Vector((x, -0.075, z))
                    )
                    if nearest_hit is None or nearest_distance is None or nearest_distance > 0.085:
                        raise RuntimeError(
                            f"Could not fit panty_{name} to the body at row={row}, column={col}; "
                            "refusing to export a stretched or floating fabric panel"
                        )
                    hit, normal, face_index = nearest_hit, nearest_normal, nearest_face
                verts.append(tuple(hit + normal.normalized() * 0.0012))
                weights_from.append(face_index)
        for row in range(rows):
            for col in range(columns):
                a = row * (columns + 1) + col
                faces.append((a, a + 1, a + columns + 2, a + columns + 1))
        mesh = bpy.data.meshes.new("panty_" + name + "_mesh")
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(_panty_material(name, colour, cut))
        mesh.update()
        obj = bpy.data.objects.new("panty_" + name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for poly in mesh.polygons:
            poly.use_smooth = True
        sub = obj.modifiers.new("tailored smooth surface", "SUBSURF")
        sub.levels = 2
        sub.render_levels = 2
        solid = obj.modifiers.new("fabric thickness", "SOLIDIFY")
        solid.thickness = 0.0018
        solid.offset = -0.35
        # Transfer the source body's vertex-group weights from the nearest vertices of each hit face.
        for group in body.vertex_groups:
            target = obj.vertex_groups.new(name=group.name)
            for index, face_index in enumerate(weights_from):
                if face_index < 0 or face_index >= len(body.data.polygons):
                    continue
                polygon = body.data.polygons[face_index]
                nearest = min(polygon.vertices, key=lambda vi: (body.data.vertices[vi].co - Vector(verts[index])).length_squared)
                try:
                    value = group.weight(nearest)
                except RuntimeError:
                    continue
                if value > 1e-6:
                    target.add([index], value, "REPLACE")
        obj.parent = body.parent
        arm = obj.modifiers.new("bikini armature", "ARMATURE")
        arm.object = armature



def _panty_material(name, colour, cut):
    """Use the same smooth, lightly woven satin shader as the selectable bras."""
    material = bpy.data.materials.new("panty_" + name + "_fabric")
    material.diffuse_color = colour
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    bsdf = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = colour
    finish = {
        "red": (0.30, 0.42), "black": (0.48, 0.28), "teal": (0.34, 0.38),
        "pink": (0.62, 0.20), "lavender": (0.68, 0.18), "christmas": (0.22, 0.62),
    }.get(name, (0.42, 0.32))
    bsdf.inputs["Roughness"].default_value = finish[0]
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = finish[1]
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1450.0
    noise.inputs["Detail"].default_value = 2.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.00008
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def add_pubic_hair(body, armature):
    """Create eight painted pubic-hair texture styles based on the supplied reference sheet.

    The colour is carried by a skin-conforming mesh with feathered alpha-like pigment
    blending; no raised strands or separate hair geometry are created.
    """
    import math
    import random
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree

    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    source_tree = KDTree(len(body.data.vertices))
    for vertex in body.data.vertices:
        source_tree.insert(vertex.co, vertex.index)
    source_tree.balance()

    # Shapes correspond, in order, to the eight panels in the user's reference:
    # light natural, narrow strip, heart, strip with stubble, small triangle,
    # medium triangle, broad triangle, and clean narrow strip.
    styles = (
        ("light-natural", "soft", 0.043, 0.044, 0.19, False),
        ("narrow-strip", "strip", 0.019, 0.047, 0.43, False),
        ("heart", "heart", 0.036, 0.041, 0.48, False),
        ("strip-with-stubble", "strip", 0.021, 0.049, 0.47, True),
        ("small-triangle", "triangle-small", 0.027, 0.037, 0.48, False),
        ("medium-triangle", "triangle-medium", 0.039, 0.043, 0.50, False),
        ("full-triangle", "triangle-full", 0.050, 0.047, 0.52, False),
        ("narrow-strip-clean", "strip", 0.020, 0.048, 0.40, False),
    )

    for style, shape, half_width, height, density, stubble in styles:
        rng = random.Random(9137 + sum(ord(ch) for ch in style))
        rows, columns = 64, 64
        verts, faces, colours, nearest = [], [], [], []
        for row in range(rows + 1):
            v = row / rows
            z = 0.786 + height * v
            for col in range(columns + 1):
                u = (col / columns) * 2.0 - 1.0
                # The silhouettes are defined from a narrow lower point to a
                # broader upper region, matching the sample sheet's front view.
                if shape == "soft":
                    width_factor = (0.20 + 0.80 * v) * (0.94 - 0.10 * v)
                elif shape == "strip":
                    width_factor = 0.58 + 0.12 * math.sin(math.pi * v)
                elif shape == "heart":
                    width_factor = (0.24 + 0.76 * math.sin(math.pi * v) ** 0.72) * (0.82 + 0.18 * v)
                elif shape == "triangle-small":
                    width_factor = 0.10 + 0.90 * v
                elif shape == "triangle-medium":
                    width_factor = 0.08 + 0.92 * v
                else:
                    width_factor = 0.06 + 0.94 * v
                local_half = half_width * width_factor
                x = local_half * u
                hit, normal, face_index, distance = bvh.ray_cast(
                    Vector((x, -1.0, z)), Vector((0.0, 1.0, 0.0)), 2.0
                )
                if hit is None:
                    raise RuntimeError(f"Could not project painted hair patch {style} onto skin")
                verts.append(tuple(hit + normal.normalized() * 0.00008))
                _, source_index, _ = source_tree.find(hit)
                nearest.append(source_index)

                # Fade the outline and ends into skin. Heart shape has two soft lobes;
                # triangle styles widen upward and finish in a narrow lower tip.
                inside = max(0.0, min(1.0, 1.0 - abs(u) ** 3.0))
                if shape == "heart":
                    lobe = 0.72 + 0.28 * math.cos((u * math.pi) / 2.0)
                    inside *= lobe
                vertical_fade = min(1.0, v * 7.0, (1.0 - v) * 8.0)
                edge_fade = inside ** 1.55
                feather = max(0.0, min(1.0, edge_fade * vertical_fade))
                feather = feather * feather * (3.0 - 2.0 * feather)
                grain = 0.78 + 0.22 * rng.random()
                amount = density * feather * grain

                # Fine stochastic pigment gives a soft hair-grain impression.
                # Stubble option adds sparse, tiny dark flecks, still painted flat.
                if stubble and rng.random() < 0.13 * feather:
                    amount = min(0.72, amount + 0.22 * feather)
                skin = (0.61, 0.37, 0.24)
                pigment = (0.20, 0.085, 0.040)
                colours.append(tuple(skin[k] * (1.0 - amount) + pigment[k] * amount for k in range(3)) + (1.0,))

        for row in range(rows):
            for col in range(columns):
                a = row * (columns + 1) + col
                faces.append((a, a + 1, a + columns + 2, a + columns + 1))

        mesh = bpy.data.meshes.new("pubic_hair_" + style + "_paint_mesh")
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        hair_attribute = mesh.color_attributes.new(name="hair_paint", type="FLOAT_COLOR", domain="POINT")
        mesh.color_attributes.active_color = hair_attribute
        attr_data = hair_attribute.data
        attr_data.foreach_set("color", [v for colour in colours for v in colour])
        material = bpy.data.materials.new("pubic_hair_" + style + "_paint")
        material.diffuse_color = (0.38, 0.22, 0.14, 1.0)
        material.use_nodes = True
        nodes, links = material.node_tree.nodes, material.node_tree.links
        bsdf = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
        attr = nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "hair_paint"
        links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.88
        bsdf.inputs["Metallic"].default_value = 0.0
        mesh.materials.append(material)
        obj = bpy.data.objects.new("pubic_hair_" + style, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for poly in mesh.polygons:
            poly.use_smooth = True
        groups = [obj.vertex_groups.new(name=group.name) for group in body.vertex_groups]
        for index, source_index in enumerate(nearest):
            for group_index, source_group in enumerate(body.vertex_groups):
                try:
                    weight = source_group.weight(source_index)
                except RuntimeError:
                    continue
                if weight > 1e-6:
                    groups[group_index].add([index], weight, "REPLACE")
        modifier = obj.modifiers.new("paint patch follows body rig", "ARMATURE")
        modifier.object = armature
        obj.parent = body.parent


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
    add_matching_bottoms(body, armature)
    add_pubic_hair(body, armature)
    # Its pelvis is around Z=0.83 m in Blender; figures.js frames that region in the browser.
    return body
