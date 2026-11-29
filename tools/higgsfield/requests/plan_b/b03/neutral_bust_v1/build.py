"""Build the portrait or render views from its saved Blender file.

blender -b -P build.py -- --output viya_neutral_bust.blend
blender -b viya_neutral_bust.blend -P build.py -- --views /tmp/viya-review
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# GroundProjection.YAW and camera elevation of scripts/combat/plan_b_preview.gd.
# This is a bust framing. Godot full-character display size is a separate check.
VIEWS = {
    "front": (0, 0), "left45": (-45, 0), "right45": (45, 0),
    "left90": (-90, 0), "right90": (90, 0), "overhead": (-18, 55),
    "rear": (180, 0), "structure": (24, 3),
}


def aim(obj, point):
    direction = Vector(point) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def studio_object(collection, label, data):
    obj = bpy.data.objects.new(label, data)
    collection.objects.link(obj)
    return obj


def light(collection, name, location, energy, color, size):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.color, data.shape, data.size = energy, color, 'DISK', size
    obj = studio_object(collection, name, data)
    obj.location = location
    aim(obj, (0, 0, .62))


def camera_pose(camera, angle, elevation):
    yaw, pitch = map(math.radians, (angle, elevation))
    center = Vector((0, 0, .28))
    camera.location = center + 10 * Vector((math.sin(yaw)*math.cos(pitch),
                                            -math.cos(yaw)*math.cos(pitch),
                                            math.sin(pitch)))
    aim(camera, center)


def register_component(builder, key):
    prior = set(bpy.data.objects)
    builder()
    objects = set(bpy.data.objects) - prior
    if not objects:
        raise RuntimeError(f"No objects produced for {key}")
    for obj in objects:
        obj["portrait_component"] = key


def organize_portrait(scene):
    model = bpy.data.collections.new("VIYA · Neutral bust")
    scene.collection.children.link(model)
    # Hair is already an independent collection, including its own pigment.
    hair_obj = next(obj for obj in scene.objects if obj.get("portrait_component") == "hair")
    hair = hair_obj.users_collection[0]
    model.children.link(hair)
    scene.collection.children.unlink(hair)
    groups = {}
    for key in ("Head and eyes", "Body", "Default outfit", "Accessories"):
        groups[key] = bpy.data.collections.new(key)
        model.children.link(groups[key])
    for obj in list(scene.objects):
        component = obj.get("portrait_component")
        if component == "face":
            key = "Head and eyes"
        elif component == "bust":
            key = obj.name.split(" • ", 1)[0]
            if key == "Accessory":
                key = "Accessories"
        else:
            continue
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        groups[key].objects.link(obj)


def build(output):
    from head import build_head
    from bust import build_bust
    from hair import build_hair

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = .1
    register_component(build_head, 'face')
    register_component(build_hair, 'hair')
    register_component(build_bust, 'bust')
    organize_portrait(scene)
    studio = bpy.data.collections.new("Portrait studio")
    scene.collection.children.link(studio)
    camera = studio_object(studio, "Portrait camera", bpy.data.cameras.new("Orthographic"))
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 4.7
    camera_pose(camera, 16, 2)

    light(studio, "Softbox", (-3.8,-5.1,6.2), 490, (1,.91,.86), 5)
    light(studio, "Fill", (3,-4,2.6), 235, (.88,.91,1), 4)
    light(studio, "Crown", (2.7,2.2,5.0), 540, (1,.77,.60), 3.2)
    scene.world = bpy.data.worlds.new("Soft neutral environment")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.67,.70,.76,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .38
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 192
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = True
    # An artist opening the file sees the actual framed model with material colors.
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.region_3d.view_perspective = 'CAMERA'
                space.overlay.show_overlays = False
                space.shading.color_type = 'MATERIAL'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = None
    scene["art_status"] = "B-03 neutral portrait study; producer review pending"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output.resolve()), compress=True)


def render_views(output, names, quick, count):
    scene = bpy.context.scene
    if not scene.camera or scene.camera.type != 'CAMERA':
        raise RuntimeError("Open the saved portrait first")
    if quick:
        scene.cycles.samples = 18
        scene.render.resolution_percentage = 55
    output.mkdir(parents=True, exist_ok=True)
    hair = [obj for obj in scene.objects if obj.get("portrait_component") == 'hair']
    settings = {obj:obj.hide_render for obj in hair}
    if count:
        views = [(f"turn_{i:03}", i*360/count, 3) for i in range(count)]
    else:
        views = [(name, *VIEWS[name]) for name in names]
    for name, yaw, pitch in views:
        for obj, was_hidden in settings.items():
            obj.hide_render = was_hidden or name == "structure"
        camera_pose(scene.camera, yaw, pitch)
        scene.render.filepath = str(output.resolve() / f"{name}.png")
        bpy.ops.render.render(write_still=True)
    meshes = [obj for obj in scene.objects if obj.type == 'MESH']
    report = {
        "source": Path(bpy.data.filepath).name,
        "blender": bpy.app.version_string,
        "mesh_objects": len(meshes),
        "mesh_control_vertices_sum": sum(len(obj.data.vertices) for obj in meshes),
        "curve_objects": sum(obj.type == 'CURVE' for obj in scene.objects),
        "armatures": sum(obj.type == 'ARMATURE' for obj in scene.objects),
        "views": {name: [yaw,pitch] for name,yaw,pitch in views},
        "camera_ortho_scale_bust_units": scene.camera.data.ortho_scale,
        "model_units_in_meters": scene.unit_settings.scale_length,
        "source_image_textures": sorted(im.name for im in bpy.data.images
                                        if im.source == 'FILE' and im.type == 'IMAGE'),
        "category_counts": {key:sum(obj.get('portrait_component')==key for obj in scene.objects)
                            for key in ('face','hair','bust')},
    }
    (output / 'render_report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--output', type=Path)
    group.add_argument('--views', type=Path)
    parser.add_argument('--only', nargs='+', choices=VIEWS, default=list(VIEWS))
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--turntable', type=int, default=0)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.output:
        build(args.output)
    else:
        render_views(args.views, args.only, args.quick, args.turntable)
