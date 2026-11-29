"""VIYA's portrait support and removable costume details, in head design units."""

from math import cos, pi, sin

import bpy
from mathutils import Vector


# Each section is (height, half width, front depth, back depth, center Y).
# The last narrow rings advance through the underside of the jaw.
BODY_SECTIONS = [
    (-1.67, 1.47, .72, .53, .045),
    (-1.65, 1.49, .71, .54, .045),
    (-1.46, 1.58, .62, .52, .045),
    (-1.23, 1.64, .51, .49, .05),
    (-1.06, 1.58, .445, .46, .055),
    (-.94, 1.43, .40, .42, .06),
    (-.86, 1.20, .38, .39, .07),
    (-.79, .91, .345, .37, .08),
    (-.69, .62, .310, .34, .09),
    (-.56, .41, .28, .33, .085),
    (-.40, .33, .285, .325, .075),
    (-.20, .285, .29, .31, .065),
    (.02, .295, .31, .325, .06),
    (.19, .322, .32, .34, .06),
    (.49, .32, .31, .32, .06),
]


def _linear(v):
    n = v / 255
    return n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4


def _material(name, color, roughness, metallic=0, specular=.3):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    rgba = tuple(_linear(int(color[i:i + 2], 16)) for i in (0, 2, 4)) + (1,)
    mat.diffuse_color = rgba
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Specular IOR Level'].default_value = specular
    return mat


def _mesh(name, vertices, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(material)
    for polygon in data.polygons:
        polygon.use_smooth = True
    return obj


def _surface(z, theta):
    """Sample the body's radius; allows the removable camisole to fit it."""
    z = max(BODY_SECTIONS[0][0], min(z, BODY_SECTIONS[-1][0]))
    for bottom, top in zip(BODY_SECTIONS, BODY_SECTIONS[1:]):
        if z <= top[0]:
            t = (z - bottom[0]) / (top[0] - bottom[0])
            rx, front, back, offset_y = (
                b + t * (a - b) for b, a in zip(bottom[1:], top[1:])
            )
            break
    c = cos(theta)
    s = sin(theta)
    ry = front if c >= 0 else back
    # Shallow central hollow at the sternum. Volume develops gradually
    # below the clavicles, well clear of the neck and face.
    fullness = .14 * max(0, min(1, (-z - 1.03) / .55))
    forward = fullness * 3.7 * s * s * max(c, 0) ** 5
    return Vector((rx * s, offset_y - ry * c - forward, z))


def _ring_faces(rows, columns):
    faces = []
    for row in range(rows - 1):
        for col in range(columns):
            a = row * columns + col
            b = row * columns + (col + 1) % columns
            faces.append((a, b, b + columns, a + columns))
    return faces


def _body(skin):
    n = 96
    verts = [_surface(section[0], i * 2 * pi / n) for section in BODY_SECTIONS for i in range(n)]
    faces = _ring_faces(len(BODY_SECTIONS), n)
    faces.extend([tuple(reversed(range(n))), tuple(range(len(verts) - n, len(verts)))])
    return _mesh('Body • neck and shoulders', verts, faces, skin)


def _path(name, points, width, material, closed=False, radii=None):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 5
    curve.bevel_depth = width
    curve.bevel_resolution = 2
    spline = curve.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for idx, (p, co) in enumerate(zip(spline.bezier_points, points)):
        p.co = co
        p.handle_left_type = 'AUTO'
        p.handle_right_type = 'AUTO'
        if radii is not None:
            p.radius = radii[idx]
    spline.use_cyclic_u = closed
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(material)
    return obj


def _shell(obj, thickness=.016):
    mod = obj.modifiers.new('Overlapping cloth edge', 'SOLIDIFY')
    mod.thickness = thickness
    mod.offset = -1
    return obj


def _camisole(ivory, stitch):
    n = 112
    rings = 22

    def top(theta):
        # Ivory panels rise onto both shoulders; the middle front meets lower.
        c = cos(theta)
        return -.85 - .55 * max(c, 0) ** 4 - .16 * max(-c, 0) ** 2

    def point(theta, t):
        z = -1.69 + (top(theta) + 1.69) * t
        x, y, _ = _surface(z, theta)
        return (x + .018 * sin(theta), y - .021 * cos(theta), z)

    verts = [point(i * 2 * pi / n, row / (rings - 1)) for row in range(rings) for i in range(n)]
    _shell(_mesh('Default outfit • ivory neckline', verts, _ring_faces(rings, n), ivory))
    _path('Default outfit • turned ivory hem', [point(i * 2 * pi / 70, 1) for i in range(70)],
          .013, stitch, closed=True)
    for side, label in ((-1, 'R'), (1, 'L')):
        fold = []
        for step in range(12):
            t = step / 11
            theta = side * (.26 * (1 - t) + .77 * t)
            x, y, z = point(theta, t)
            fold.append((x, y - .006, z))
        _path('Default outfit • panel stitch ' + label, fold, .007, stitch,
              radii=[.3] + [.8] * 10 + [.2])


def _collar(leather, lining, gold):
    """Open, flared collar. Each leaf has a soft ivory facing and a dark back."""
    for sign, label in ((-1, 'R'), (1, 'L')):
        n = 44
        rows = 5

        def point(i, j):
            t = i / (n - 1)
            h = j / (rows - 1)
            theta = .23 + (pi - .23) * t
            c = cos(theta)
            s = sin(theta)
            z0 = -.54 - .17 * max(c, 0) ** 2
            height = .33 + .09 * (1 - c) / 2
            z = z0 + h * height - .08 * max(c, 0) ** 2 * h
            x, y, _ = _surface(z, theta)
            collar_flare = .026 + .083 * h * h
            return (sign * (x + collar_flare * s), y - collar_flare * c, z)

        faces = []
        for row in range(rows - 1):
            for col in range(n - 1):
                a = row * n + col
                face = (a, a + 1, a + n + 1, a + n)
                faces.append(face if sign > 0 else tuple(reversed(face)))
        vertices = [point(i, j) for j in range(rows) for i in range(n)]
        leaf = _shell(_mesh('Default outfit • standing collar ' + label, vertices, faces, leather), .018)
        leaf.data.materials.append(lining)
        for polygon in leaf.data.polygons:
            if polygon.index % (n - 1) < 12:
                polygon.material_index = 1
        _path('Default outfit • collar piping ' + label,
              [point(i, rows - 1) for i in range(n)], .012, gold)
        _path('Default outfit • collar closure ' + label,
              [point(i, 0) for i in range(n)], .012, gold)


def _pauldron(sign, label, enamel, gold, dark_gold):
    """A shallow, swept lamellar cap; the open underside overlaps the shoulder."""
    sides = 72
    segments = 12

    def point(angle, r):
        c, s = cos(angle), sin(angle)
        x0 = 1.24
        x = x0 + .54 * r * c
        y = .055 + .46 * r * s
        z = -.72 - .20 * (x - x0) - .235 * r * r - .065 * r ** 5 * max(c, 0) ** 3
        return (sign * x, y, z)

    verts = [point(0, 0)]
    verts.extend(point(i * 2 * pi / sides, j / segments)
                 for j in range(1, segments + 1) for i in range(sides))
    faces = [(0, i + 1, (i + 1) % sides + 1) for i in range(sides)]
    for row in range(1, segments):
        inner = 1 + (row - 1) * sides
        outer = inner + sides
        for i in range(sides):
            nxt = (i + 1) % sides
            faces.append((inner + i, outer + i, outer + nxt, inner + nxt))
    if sign < 0:
        faces = [tuple(reversed(f)) for f in faces]
    obj = _shell(_mesh('Default outfit • shoulder plate ' + label, verts, faces, enamel), .035)
    for radius, mat, width in ((1, gold, .021), (.80, dark_gold, .009)):
        _path('Default outfit • inlaid rim ' + label + str(radius),
              [point(i * 2 * pi / 48, radius) for i in range(48)], width, mat, closed=True)
    # One small embossed spear detail faces the viewer. Its line bends with the plate.
    coords = []
    for angle, radius in ((-1.8, .88), (-1.68, .58), (-1.56, .31), (-1.4, .67), (-1.3, .88)):
        x, y, z = point(angle, radius)
        coords.append((x, y, z + .01))
    _path('Default outfit • brass engraving ' + label, coords, .012, gold,
          radii=[.2, .8, 1, .8, .2])


def _shoulder_wrap(sign, label, leather, antique):
    """A fitted leather cap beneath the metal plate, cut diagonally over the arm."""
    n, rows = 32, 18

    def point(t, h):
        theta = .99 + 1.95 * t
        z_bottom = -1.67 + .095 * sin(pi * t)
        z_top = -.88 - .13 * (1 - sin(pi * t))
        z = z_bottom + h * (z_top - z_bottom)
        # At the upper edge the shoulder strap narrows before passing beneath the plate.
        theta += .14 * (1 - 2 * t) * h * h
        x, y, _ = _surface(z, theta)
        return (sign * (x + .025 * sin(theta)), y - .031 * cos(theta), z)

    vertices = [point(i / (n - 1), j / (rows - 1)) for j in range(rows) for i in range(n)]
    faces = []
    for j in range(rows - 1):
        for i in range(n - 1):
            a = j * n + i
            f = (a, a + 1, a + n + 1, a + n)
            faces.append(f if sign > 0 else tuple(reversed(f)))
    _shell(_mesh('Default outfit • leather shoulder underlay ' + label, vertices, faces, leather))
    _path('Default outfit • shoulder binding ' + label,
          [point(0, j / 15) for j in range(16)], .011, antique)
    # A compact clasp sits against the lower edge of the standing collar.
    _path('Default outfit • clasp braid ' + label,
          [(sign * .14, -.259, -.645), (sign * .094, -.276, -.682),
           (sign * .033, -.296, -.695)], .012, antique)


def _pendant(name, center, width, height, depth, material):
    """Cut-metal lozenge with raised, faceted ridge."""
    x, y, z = center
    edge = [(x, y, z + height), (x + width, y, z), (x, y, z - height), (x - width, y, z)]
    vertices = edge + [(x, y - depth, z), (x, y + depth * .5, z)]
    faces = [(4, (i + 1) % 4, i) for i in range(4)] + [(5, i, (i + 1) % 4) for i in range(4)]
    obj = _mesh(name, vertices, faces, material)
    for p in obj.data.polygons:
        p.use_smooth = False
    return obj


def build_bust():
    """Create a closed neutral neck/shoulder form plus separate portrait wardrobe pieces."""
    skin = _material('Viya | rose ivory skin', 'f1bcb0', .63, specular=.24)
    ivory = _material('Viya | woven antique ivory', 'e4d8c7', .79)
    stitch = _material('Viya | ivory gathered seam', 'c7af95', .76)
    leather = _material('Viya | dark lacquered gorget', '2b202b', .41, .22)
    enamel = _material('Viya | warm black plate', '382b32', .34, .55)
    gold = _material('Viya | old gilt', 'be9766', .32, .67)
    antique = _material('Viya | chased bronze', '8d6649', .37, .61)
    _body(skin)
    _camisole(ivory, stitch)
    _collar(leather, ivory, gold)
    _pendant('Default outfit • collar clasp', (0, -.308, -.69), .075, .092, .027, gold)
    for sign, label in ((-1, 'R'), (1, 'L')):
        _shoulder_wrap(sign, label, leather, antique)
        _pauldron(sign, label, enamel, gold, antique)
        x = sign * .806
        # Open, fine wire between the lobe and faceted pendant retains its outline in profile.
        _path('Accessory • earring wire ' + label,
              [(x, -.028, .79), (x + sign * .022, -.035, .70),
               (x + sign * .013, -.045, .642)], .012, gold)
        _pendant('Accessory • gilt drop ' + label, (x + sign * .013, -.045, .535),
                 .055, .113, .031, gold)
