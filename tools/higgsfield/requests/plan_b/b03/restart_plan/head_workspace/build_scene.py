"""Build the VIYA head review workspace from the four user-supplied drawings.

Run with the system Python and Pillow. The script calls Blender in background mode.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REFERENCES = HERE.parent.parent / "face_reference_v1" / "face_landmarks.json"
CROPS = {
    "front": (600, 7, 936, 343),
    "screen_right_profile": (631, 15, 967, 351),
    "screen_left_profile": (560, 21, 896, 357),
    "back": (596, 7, 932, 343),
}

# Blender object space: -Y faces forward and +Z is up.
VIEWS = (
    (1, "Front", 0, 0, "front"),
    (20, "Three-quarter A", 45, 0, None),
    (40, "Profile facing left", 90, 0, "screen_left_profile"),
    (60, "Back", 180, 0, "back"),
    (80, "Profile facing right", -90, 0, "screen_right_profile"),
    (100, "Three-quarter B", -45, 0, None),
    (120, "Game angle", 0, 55, None),
)


def prepare(destination):
    from PIL import Image

    references = json.loads(REFERENCES.read_text(encoding="utf-8"))["references"]
    root = HERE.parents[6]
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        for source in references:
            path = root / source["path"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError(f"Unexpected source bytes: {path}")
            with Image.open(path) as image:
                image.crop(CROPS[source["id"]]).save(folder / f'{source["id"]}.png')
        subprocess.run(
            [
                "blender", "-b", "--python-exit-code", "1", "--python", str(HERE / "build_scene.py"),
                "--", str(folder), str(destination),
            ],
            check=True,
        )


def build(crops, destination):
    from math import cos, radians, sin

    import bpy
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "VIYA | B-03-03 Head Study"
    scene.frame_end = VIEWS[-1][0]
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.60, 0.60, 0.60)
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("Gray Review Background")
    scene.world.color = (0.095, 0.095, 0.095)
    scene.view_settings.view_transform = "Standard"

    cameras = bpy.data.collections.new("Review Cameras")
    scene.collection.children.link(cameras)
    scene.collection.children.link(bpy.data.collections.new("Head Geometry"))

    for frame, name, yaw, pitch, reference in VIEWS:
        yaw, pitch = radians(yaw), radians(pitch)
        direction = Vector((sin(yaw) * cos(pitch), -cos(yaw) * cos(pitch), sin(pitch)))
        data = bpy.data.cameras.new(name)
        data.type = "ORTHO"
        data.ortho_scale = 2.6

        camera = bpy.data.objects.new(name, data)
        camera.location = direction * 5
        camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        cameras.objects.link(camera)
        scene.timeline_markers.new(name, frame=frame).camera = camera

        if reference:
            picture = bpy.data.images.load(str(crops / f"{reference}.png"))
            picture.pack()
            picture.filepath = f"//source_crops/{reference}.png"
            overlay = data.background_images.new()
            overlay.image = picture
            overlay.alpha = 0.52
            overlay.display_depth = "BACK"
            data.show_background_images = True

    scene.camera = bpy.data.objects["Front"]
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.overlay.show_overlays = False

    notes = bpy.data.texts.new("B-03-03 | Read Me")
    notes.write(
        "VIYA: neutral head form workspace\n\n"
        "Place fresh head geometry in Head Geometry. Front is -Y. Use the same head at every camera marker.\n"
        "The four camera backgrounds are packed crops of the supplied illustrations. "
        "Their framing is illustrative; use each independently. Hidden contours stay unknown.\n"
        "Check cheek volume and the jaw turn in front and both three-quarter views. "
        "Check the depth of the nose, closed lips and chin in both profiles. "
        "Check those forms on the clay render before hair, makeup or expression.\n"
        "The workspace includes cameras and drawings. Head Geometry starts empty.\n"
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        source, output = sys.argv[sys.argv.index("--") + 1 :]
        build(Path(source), Path(output))
    else:
        target = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE / "viya_head_workspace.blend"
        prepare(target)
