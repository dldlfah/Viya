"""Render a fixed set of orthographic views of the imported head."""
import argparse
import hashlib
import json
from math import cos, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


def camera_direction(yaw, pitch):
    yaw, pitch = radians(yaw), radians(pitch)
    return Vector((sin(yaw) * cos(pitch), -cos(yaw) * cos(pitch), sin(pitch)))


def add_area(scene, center, extent, name, position, power):
    light = bpy.data.lights.new(name, 'AREA')
    light.energy = power * extent ** 2
    light.shape = 'DISK'
    light.size = 2.1 * extent
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = center + Vector(position) * extent
    obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()


def render(raw, output, front_yaw, orientation_check):
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(raw.resolve()))
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    meshes = [obj for obj in scene.objects if obj.type == 'MESH']
    if not meshes:
        raise RuntimeError('No mesh imported')
    points = [obj.matrix_world @ Vector(v) for obj in meshes for v in obj.bound_box]
    lo = Vector([min(v[i] for v in points) for i in range(3)])
    hi = Vector([max(v[i] for v in points) for i in range(3)])
    center = (lo + hi) * 0.5
    extent = max(hi - lo)
    source = dict(
        sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
        blender_version=bpy.app.version_string,
        bounds_min=list(lo), bounds_max=list(hi), front_yaw_from_blender_neg_y=front_yaw,
        meshes=[], skins=sum(o.type == 'ARMATURE' for o in scene.objects),
        animations=len(bpy.data.actions),
        images=[dict(name=i.name, size=list(i.size), packed=bool(i.packed_file))
                for i in bpy.data.images if i.type == 'IMAGE'],
    )
    for obj in meshes:
        mesh = obj.data
        mesh.calc_loop_triangles()
        source['meshes'].append(dict(name=obj.name, vertices=len(mesh.vertices), faces=len(mesh.polygons),
                                      triangles=len(mesh.loop_triangles), uv_layers=len(mesh.uv_layers),
                                      materials=[mat.name for mat in mesh.materials if mat]))
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.resolution_x = 440 if orientation_check else 560
    scene.render.resolution_y = 500 if orientation_check else 640
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'Standard'
    world = bpy.data.worlds.new('Neutral review')
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.7, 0.7, 0.7, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.62
    rotation = Matrix.Rotation(radians(front_yaw), 3, 'Z')
    lights = [('Key', (-1.6, -2.2, 2.4), 75),
              ('Fill', (1.7, -1.5, 1.15), 50),
              ('Rim', (0, 2.3, 1.5), 65)]
    for name, position, power in lights:
        add_area(scene, center, extent, name, rotation @ Vector(position), power)
    camera_data = bpy.data.cameras.new('Review Camera')
    camera = bpy.data.objects.new('Review Camera', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = 1.13 * extent
    camera_data.clip_start = max(0.00001, extent * 0.01)
    camera_data.clip_end = extent * 20
    material = bpy.data.materials.new('Clay')
    material.use_nodes = True
    shader = material.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (0.39, 0.39, 0.39, 1)
    shader.inputs['Roughness'].default_value = 0.78
    if orientation_check:
        views = {f'yaw_{yaw}': (yaw, 0) for yaw in (0, 90, 180, 270)}
        modes = ['surface']
    else:
        views = {'front': (0,0), 'left_threequarter': (45,0), 'right_threequarter': (-45,0),
                 'left_profile': (90,0), 'right_profile': (-90,0), 'back': (180,0), 'high_55': (0,55)}
        modes = ['surface','clay']
    for mode in modes:
        scene.view_layers[0].material_override = material if mode == 'clay' else None
        for name, (yaw, pitch) in views.items():
            camera.location = center + camera_direction(front_yaw + yaw,pitch) * (extent * 3)
            camera.rotation_euler = (center - camera.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath = str(output.resolve() / f'{mode}_{name}.png')
            bpy.ops.render.render(write_still=True)
    source['views_from_front'] = views
    source['modes'] = modes
    (output / 'structure.json').write_text(json.dumps(source, indent=2) + '\n')


args = argparse.ArgumentParser()
args.add_argument('raw', type=Path)
args.add_argument('output', type=Path)
args.add_argument('--front-yaw', type=float, default=0)
args.add_argument('--orientation-check', action='store_true')
p = args.parse_args(sys.argv[sys.argv.index('--')+1:])
render(p.raw, p.output, p.front_yaw, p.orientation_check)
