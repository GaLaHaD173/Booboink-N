"""Clinical front-facing lower torso and external pelvic anatomy, in metres."""
import math
import numpy as np
import bpy
from . import look

def ellipsoid(name, centre, radii, material, segments=64, rings=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=centre)
    ob=bpy.context.object
    ob.name=name
    ob.scale=radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(material)
    ob.data.shade_smooth()
    return ob

def assemble():
    """A continuous lower-abdominal/hip silhouette with restrained, clinical external anatomy."""
    skin=look.skin()
    # Front is -Y. The torso is cropped at the waist and upper thighs for a focused anatomical plate.
    ellipsoid("body_lower_abdomen",(0.0,0.012,0.105),(0.174,0.080,0.205),skin,80,56)
    ellipsoid("body_left_hip",(0.118,0.004,-0.045),(0.095,0.090,0.155),skin)
    ellipsoid("body_right_hip",(-0.118,0.004,-0.045),(0.095,0.090,0.155),skin)
    ellipsoid("body_left_upper_thigh",(0.105,0.018,-0.205),(0.083,0.090,0.155),skin)
    ellipsoid("body_right_upper_thigh",(-0.105,0.018,-0.205),(0.083,0.090,0.155),skin)
    # Soft central mons contour and subtle paired external folds, presented as neutral medical anatomy.
    ellipsoid("pubic_mound",(0.0,-0.070,-0.085),(0.073,0.027,0.060),skin,64,40)
    ellipsoid("external_fold_left",(0.020,-0.094,-0.135),(0.018,0.010,0.045),skin,40,28)
    ellipsoid("external_fold_right",(-0.020,-0.094,-0.135),(0.018,0.010,0.045),skin,40,28)
    ellipsoid("central_anatomical_detail",(0.0,-0.100,-0.139),(0.008,0.006,0.027),skin,32,24)

# Build revision: regenerate after correcting the export entry point.
