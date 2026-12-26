// What the page shows: the figures it turns between, in this order, and the outfit they wear in Studio. Every value
// that belongs to one figure is here, so another figure is another entry.

// Cloudflare keeps a copy per address. ?v= is the start of the file's sha256: model/build.py prints it after a build.
export const FIGURES = {
  front: {
    file: "booboink.glb?v=b0fe1353",
    title: "Boobies Boink Simulator",
    // Metres the camera must fit, the height of the ellipse the picture fades out in, and the height it looks at.
    frame: { width: 0.35, height: 0.25, fade: 0.143, centre: 0.012 },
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
    snow: ["body", "cup_left", "cup_right"],
    fur: { pieces: ["cup_left", "cup_right"], waist: false },
    // The bell hangs from the middle of this mesh, or from the loose end with this number in its cloth chart.
    bell: { mesh: "ties", tail: 0 },
    cloth: false,
  },
  rear: {
    file: "booty.glb?v=331bdae2",
    title: "Booty Boink Simulator",
    // ?booty opens the page on this figure.
    query: "booty",
    frame: { width: 0.402, height: 0.304, fade: 0.19, centre: -0.003 },
    // The joint names of model/booboink/booty.py. These springs are slower, linked to each other and driven less.
    rig: {
      bones: ["hip_L", "hip_R"], tips: ["follow_L", "follow_R"],
      hz: 1.62, damping: 0.16, spread: 0.14, travel: 0.033, gap: 0.005, radius: 0.091,
      swing: 2.3, slide: 0.77, followHz: 2.85, followGain: 0.54, coupling: 22, drag: 1.8, driveGain: 0.68, stop: 0.4,
    },
    grip: { reach: 0.109, top: 0.045 },
    heat: 0.46, film: 440, anatomy: "hips",
    snow: ["body", "bottoms"],
    fur: { pieces: ["bottoms"], waist: true },
    bell: { mesh: "bands", tail: 4 },
    cloth: true,
  },
};

// festive adds the fur trim, the bell, the snow and the update label. key and rim are the colours of two lights.
const OUTFITS = {
  plain: { cloth: "fabric", key: 0xfff2ea, rim: 0xffded7, festive: false },
  christmas: { cloth: "velvet", key: 0xffead8, rim: 0xffd5ae, festive: true },
};
export const OUTFIT = OUTFITS.christmas;
