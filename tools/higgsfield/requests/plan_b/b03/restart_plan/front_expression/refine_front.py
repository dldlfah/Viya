"""Refine the imported VIYA head in Blender and render matched comparisons."""
import argparse
import hashlib
import json
from math import cos, exp, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector

INPUT_SHA = '5dbd3bcbeb08ea957789eb06d63a62e87580e798a6034b013fdd9236b3cff4f5'
# Screen positions refer to the fixed front render of the imported, unedited mesh.
EYES = ((231.0, 232.5), (321.5, 231.0))
VIEWS = {'front': (0, 0), 'left_threequarter': (45, 0), 'right_threequarter': (-45, 0),
         'left_profile': (90, 0), 'right_profile': (-90, 0), 'back': (180, 0), 'high_55': (0, 55)}


def bell(value, radius):
    return exp(-0.5 * (value / radius) ** 2)


def ease(lo, hi, value):
    t = min(1.0, max(0.0, (value - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def camera_direction(yaw, pitch):
    y, p = radians(yaw), radians(pitch)
    return Vector((cos(y) * cos(p), sin(y) * cos(p), sin(p)))


def build_scene(raw, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(raw.resolve()))
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    obj = next(o for o in scene.objects if o.type == 'MESH')
    corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    lo = Vector([min(p[i] for p in corners) for i in range(3)])
    hi = Vector([max(p[i] for p in corners) for i in range(3)])
    center, extent = (lo + hi) * 0.5, max(hi - lo)
    camera = bpy.data.objects.new('VIYA review camera', bpy.data.cameras.new('Orthographic review'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 1.13 * extent
    camera.data.clip_start, camera.data.clip_end = extent * 0.01, extent * 20
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'Standard'
    world = bpy.data.worlds.new('Neutral review')
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes['Background']
    background.inputs['Color'].default_value = (0.7, 0.7, 0.7, 1)
    background.inputs['Strength'].default_value = 0.62
    for name, direction, power in [
        ('Key', (2.2, -1.6, 2.4), 75), ('Fill', (1.5, 1.7, 1.15), 50), ('Rim', (-2.3, 0, 1.5), 65)
    ]:
        data = bpy.data.lights.new(name, 'AREA')
        data.energy = power * extent ** 2
        data.size = 2.1 * extent
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = center + Vector(direction) * extent
        light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
    return scene, obj, camera, center, extent


def soft_region(x, y, center_x, center_y, width, height):
    return bell(x - center_x, width) * bell(y - center_y, height)


def sculpt(obj, camera, center):
    frame = camera.data.view_frame(scene=bpy.context.scene)
    span_x = max(v.x for v in frame) - min(v.x for v in frame)
    span_y = max(v.y for v in frame) - min(v.y for v in frame)
    inv = obj.matrix_world.to_3x3().inverted()
    mesh = obj.data
    # The same position must receive the same displacement on both sides of a UV seam.
    obj.shape_key_add(name='Basis')
    key = obj.shape_key_add(name='VIYA neutral expression refinement')
    eye_masks = mesh.color_attributes.new(name='VIYA eye controls', type='FLOAT_COLOR', domain='POINT')
    lip_masks = mesh.color_attributes.new(name='VIYA lip controls', type='FLOAT_COLOR', domain='POINT')
    statistics = {'changed_vertices': 0, 'max_displacement': 0.0, 'mask_vertices': 0}
    for v in mesh.vertices:
        p = obj.matrix_world @ v.co
        px, py = 280 + (p.y - center.y) / span_x * 560, 320 - (p.z - center.z) / span_y * 640
        # Limit changes to the anterior facial envelope. Fringe in front of the eyes
        # has substantially higher depth and is excluded from these eye masks.
        face = ease(.128, .166, p.x) * (1 - ease(.241, .265, p.x))
        mid = max(0.0, 1.0 - ((px - 278.0) / 78.0) ** 2)
        lower = face * mid * ease(260, 283, py) * (1 - ease(356, 378, py))
        chin = lower * soft_region(px, py, 278, 354, 39, 26)
        cheek = lower * bell(py - 314, 29)
        nose = soft_region(px, py, 278, 271, 10, 17) * ease(.208, .237, p.x)
        nose *= (1 - ease(.291, .308, p.x)) * ease(261, 269, py)
        shadow = ink = iris = lid = 0.0
        for eye_x, eye_y in EYES:
            at_eye = face * (1 - ease(.220, .243, p.x))
            eyelid = soft_region(px, py, eye_x, eye_y - 9.0, 23.0, 6.5) * at_eye
            lash = soft_region(px, py, eye_x, eye_y - 4.5, 24.0, 5.2) * at_eye
            ir = soft_region(px, py, eye_x, eye_y + 2.2, 9.0, 7.2) * at_eye
            shadow = max(shadow, eyelid)
            ink = max(ink, lash)
            iris = max(iris, ir)
            lid = max(lid, lash * bell(px - eye_x, 16.0))
        mouth = face * soft_region(px, py, 277.8, 311, 18, 6.2)
        lip_gloss = face * soft_region(px, py, 277.8, 316.5, 12, 2.9)
        lip_line = face * soft_region(px, py, 277.8, 310.6, 21, 2.5)
        if max(shadow, ink, iris, mouth) > .03:
            statistics['mask_vertices'] += 1
        eye_masks.data[v.index].color = (shadow, ink, iris, 1)
        lip_masks.data[v.index].color = (mouth, lip_gloss, lip_line, 1)

        side = min(1.0, max(-1.0, (px - 278.0) / 42.0))
        shift = Vector((-.008 * nose, .0055 * cheek * side, .009 * chin - .0026 * lid))
        if shift.length > 1e-6:
            key.data[v.index].co = v.co + inv @ shift
            statistics['changed_vertices'] += 1
            statistics['max_displacement'] = max(statistics['max_displacement'], shift.length)
    key.value = 1.0
    return key, statistics


def build_material(original):
    edited = original.copy()
    edited.name = 'VIYA | Eye definition and neutral lip color'
    nt = edited.node_tree
    shader = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    base = shader.inputs['Base Color'].links[0].from_socket
    rgb_to_bw = nt.nodes.new('ShaderNodeRGBToBW')
    rgb_to_bw.label = 'Keep lash treatment on existing darker pigment'
    rgb_to_bw.location = (-900, 80)
    nt.links.new(base, rgb_to_bw.inputs['Color'])
    remap = nt.nodes.new('ShaderNodeMapRange')
    remap.location = (-700, 50)
    remap.clamp = True
    for label, value in [('From Min', .028), ('From Max', .225), ('To Min', 1.0), ('To Max', 0.0)]:
        remap.inputs[label].default_value = value
    nt.links.new(rgb_to_bw.outputs['Val'], remap.inputs['Value'])

    def controls(name, y):
        attr = nt.nodes.new('ShaderNodeVertexColor')
        attr.layer_name = name
        attr.location = (-1120, y)
        separate = nt.nodes.new('ShaderNodeSeparateColor')
        separate.location = (-920, y)
        nt.links.new(attr.outputs['Color'], separate.inputs['Color'])
        return separate

    def multiply(a, b, pos):
        node = nt.nodes.new('ShaderNodeMath')
        node.operation = 'MULTIPLY'
        node.location = pos
        nt.links.new(a, node.inputs[0])
        if isinstance(b, (int, float)):
            node.inputs[1].default_value = b
        else:
            nt.links.new(b, node.inputs[1])
        return node.outputs[0]

    def layer(source, mask, color, label, pos, blend='MULTIPLY'):
        node = nt.nodes.new('ShaderNodeMixRGB')
        node.label = label
        node.location = pos
        node.blend_type = blend
        nt.links.new(mask, node.inputs[0])
        nt.links.new(source, node.inputs[1])
        node.inputs[2].default_value = (*color, 1)
        return node.outputs[0]

    eyes = controls('VIYA eye controls', 410)
    lips = controls('VIYA lip controls', -210)
    eye_pigment = multiply(eyes.outputs['Green'], remap.outputs['Result'], (-515, 310))
    lip_pigment = multiply(lips.outputs['Blue'], remap.outputs['Result'], (-510, -360))
    color = layer(base, eyes.outputs['Red'], (1.00, .71, .76), 'Muted rose on upper eyelids', (-275, 440))
    color = layer(color, eye_pigment, (.26, .19, .25), 'Define the existing upper lash line', (-65, 420))
    color = layer(color, eyes.outputs['Blue'], (1.22, .87, .83), 'Warm brown-red iris', (140, 390))
    color = layer(color, lips.outputs['Red'], (1.04, .77, .81), 'Soft muted rose lips', (350, 360))
    color = layer(color, lip_pigment, (.67, .58, .66), 'Read the closed lip line', (560, 330))
    light = multiply(lips.outputs['Green'], .08, (-505, -600))
    color = layer(color, light, (.60, .27, .25), 'Subtle lower lip sheen', (770, 300), 'SCREEN')
    shader.location = (1000, 300)
    nt.links.new(color, shader.inputs['Base Color'])
    return edited


def position_camera(camera, center, extent, yaw, pitch):
    camera.location = center + camera_direction(yaw, pitch) * (extent * 3)
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()


def main(args):
    assert hashlib.sha256(args.raw.read_bytes()).hexdigest() == INPUT_SHA
    args.output.mkdir(parents=True, exist_ok=True)
    scene, obj, cam, center, extent = build_scene(args.raw, args.samples)
    old = obj.data.materials[0]
    old.use_fake_user = True
    key, stats = sculpt(obj, cam, center)
    new = build_material(old)
    obj.name = 'VIYA head draft | facial expression'
    obj['source_glb_sha256'] = INPUT_SHA
    for side, (yaw, pitch) in VIEWS.items():
        if args.preview and side not in ('front', 'left_threequarter', 'high_55'):
            continue
        if not args.preview and side != 'front':
            scene.render.resolution_percentage = 57
        position_camera(cam, center, extent, yaw, pitch)
        for mode in ('before', 'after'):
            active = mode == 'after'
            key.value = float(active)
            obj.data.materials[0] = new if active else old
            scene.render.filepath = str((args.output / f'{mode}_{side}.png').resolve())
            bpy.ops.render.render(write_still=True)
    key.value = 1.0
    obj.data.materials[0] = new
    position_camera(cam, center, extent, 0, 0)
    scene.render.resolution_percentage = 100
    scene.render.filepath = '//viya_face_review.png'
    if not args.preview:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str((args.output / 'viya_front_expression.blend').resolve()), compress=True)
    report = {'source_glb_sha256': INPUT_SHA, 'blender': bpy.app.version_string,
              'vertices': len(obj.data.vertices), 'faces': len(obj.data.polygons),
              'views': VIEWS, 'shape_key': key.name, **stats}
    (args.output / 'inspection.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('raw', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--samples', type=int, default=32)
    parser.add_argument('--preview', action='store_true')
    main(parser.parse_args(sys.argv[sys.argv.index('--') + 1:]))
