// What the page shows: the figures it turns between, in this order, and the outfit they wear in Studio. Every value
// that belongs to one figure is here, so another figure is another entry.

// Cloudflare keeps a copy per address. ?v= is the start of the file's sha256: model/build.py prints it after a build.
export const FIGURES = {
  front: {
    file: "booboink.glb?v=5750a5cc",
    // The name on the title and on the button that leads here, and that button's drawing as a path in a box of 24.
    name: "Boobies",
    icon: "M3 16.5a4 4 0 1 0 8 0 4 4 0 1 0-8 0M13 17a4 4 0 1 0 8 0 4 4 0 1 0-8 0"
      + "M7.5 12.5C8 8.5 10 5.5 13 4c1 3 2.5 6 3.8 9M13 4c2-1.6 4.6-1.6 6.6 0-2 1.6-4.6 1.6-6.6 0z",
    // Metres the camera must fit, the height of the ellipse the picture fades out in, and the height it looks at.
    frame: { width: 0.35, height: 0.25, fade: 0.143, centre: 0.012 },
    // How deep the upright axis runs that the body turns about when it shakes: the middle of the trunk, in metres.
    axis: -0.06,
    // The bone names of model/booboink/rig.py and its breast radius, then the springs of physics.js.
    rig: {
      bones: ["breast_L", "breast_R"], tips: ["tip_L", "tip_R"],
      hz: 2.0, damping: 0.12, spread: 0.06, travel: 0.035, gap: 0.015, radius: 0.078,
      swing: 2.5, slide: 0.85, followHz: 3.3, followGain: 0.6, coupling: 0, drag: 0, driveGain: 1, stop: 0,
    },
    // How near a mass a finger must land to hold it, and the height above which it holds nothing, in metres.
    grip: { reach: 0.085, top: Infinity },
    // Width of the touch map in metres and of the X-ray and warmth maps in mm, and which body imaging.js draws.
    heat: 0.36, film: 320, anatomy: "chest",
    // The meshes snow settles on, and the pieces that get a fur trim: round each cup, or along one waist.
    snow: ["body"],
    fur: { pieces: [], waist: false },
    bell: null,
    cloth: false,
  },
  lower: {
    file: "lower-front.glb?v=fcef6523",
    name: "Lower Front",
    icon: "M5 4h14l-2 6-1 10H8L7 10zM8 10h8",
    frame: { width: 0.30, height: 0.36, fade: 0.22, centre: 0.835 },
    axis: 0,
    rig: { bones: ["lower_jiggle_L", "lower_jiggle_R"], tips: ["lower_tip_L", "lower_tip_R"], hz: 1.62, damping: 0.16, spread: 0.14, travel: 0.033, gap: 0.005, radius: 0.091, swing: 2.3, slide: 0.77, followHz: 2.85, followGain: 0.54, coupling: 22, drag: 1.8, driveGain: 0.68, stop: 0.4 },
    grip: { reach: 0.08, top: Infinity },
    heat: 0.46, film: 440, anatomy: "hips",
    snow: ["body"], fur: { pieces: [], waist: false }, bell: null, cloth: false,
  },
  rear: {
    file: "booty.glb?v=2c83145c",
    name: "Booty",
    icon: "M12 7.5C8 5.5 4 8.5 4 13c0 4.5 3.5 8 8 8s8-3.5 8-8c0-4.5-4-7.5-8-5.5zM12 7.5c1.7 3 1.7 6.5.4 9.5"
      + "M12 7.5C12 5 13.8 3 17 3c0 2.5-1.8 4.5-5 4.5z",
    // ?booty opens the page on this figure.
    query: "booty",
    frame: { width: 0.402, height: 0.304, fade: 0.19, centre: -0.003 },
    axis: 0.05,
    // The joint names of model/booboink/booty.py. These springs are slower, linked to each other and driven less.
    rig: {
      bones: ["hip_L", "hip_R"], tips: ["follow_L", "follow_R"],
      hz: 1.62, damping: 0.16, spread: 0.14, travel: 0.033, gap: 0.005, radius: 0.091,
      swing: 2.3, slide: 0.77, followHz: 2.85, followGain: 0.54, coupling: 22, drag: 1.8, driveGain: 0.68, stop: 0.4,
    },
    grip: { reach: 0.109, top: 0.045 },
    heat: 0.46, film: 440, anatomy: "hips",
    snow: ["body"],
    fur: { pieces: [], waist: false },
    bell: null,
    cloth: false,
  },
};

// festive adds the fur trim, the bell, the snow and the update label. key and rim are the colours of two lights.
const OUTFITS = {
  plain: { cloth: "fabric", key: 0xfff2ea, rim: 0xffded7, festive: false },
  christmas: { cloth: "velvet", key: 0xffead8, rim: 0xffd5ae, festive: true },
};
export const OUTFIT = OUTFITS.christmas;
