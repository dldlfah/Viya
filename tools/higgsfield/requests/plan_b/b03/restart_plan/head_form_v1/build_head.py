"""Build and render an editable, untextured VIYA head study in Blender 4.3."""
import math
from bisect import bisect_right
import sys
from pathlib import Path

import bmesh
import bpy

# Hand-set cross sections. Z is height, X is width, and smaller Y faces forward.
# The front half of each section explicitly places the central profile, cheek
# and side of the face. The rear half closes the cranium through the ear plane.
X_FRACTIONS = (0, .085, .185, .31, .455, .595, .73, .87, 1)
SECTIONS = (
    # z, half width, jaw lift toward ear, rear depth, nine front depth samples
    (-1.19, .284, .000, .395, (-.236,-.232,-.222,-.202,-.170,-.121,-.058,.027,.115)),
    (-1.09, .277, .000, .398, (-.240,-.237,-.225,-.207,-.176,-.123,-.060,.028,.118)),
    (-1.01, .289, .028, .405, (-.280,-.271,-.254,-.222,-.181,-.119,-.045,.039,.134)),
    (-.973, .352, .106, .421, (-.467,-.452,-.411,-.354,-.277,-.174,-.074,.043,.146)),
    (-.938, .451, .158, .444, (-.554,-.545,-.522,-.469,-.380,-.271,-.159,-.039,.115)),
    (-.898, .461, .171, .474, (-.609,-.607,-.595,-.561,-.502,-.414,-.296,-.154,.066)),
    (-.854, .513, .158, .500, (-.650,-.650,-.641,-.613,-.566,-.489,-.379,-.219,.031)),
    (-.775, .557, .126, .548, (-.676,-.675,-.664,-.644,-.601,-.536,-.429,-.255,.011)),
    (-.676, .585, .093, .613, (-.670,-.669,-.663,-.645,-.608,-.551,-.442,-.262,-.003)),
    (-.581, .605, .057, .676, (-.660,-.658,-.650,-.642,-.613,-.554,-.442,-.268,-.014)),
    (-.532, .618, .046, .689, (-.671,-.668,-.660,-.647,-.619,-.558,-.441,-.271,-.024)),
    (-.505, .626, .041, .695, (-.688,-.682,-.672,-.653,-.623,-.562,-.444,-.274,-.029)),
    (-.482, .635, .034, .703, (-.674,-.677,-.672,-.657,-.625,-.568,-.451,-.281,-.030)),
    (-.466, .640, .030, .707, (-.696,-.700,-.679,-.658,-.625,-.572,-.455,-.286,-.031)),
    (-.433, .648, .024, .713, (-.677,-.680,-.675,-.658,-.626,-.576,-.462,-.292,-.034)),
    (-.369, .661, .012, .726, (-.673,-.676,-.664,-.646,-.622,-.579,-.470,-.302,-.035)),
    (-.306, .674, .008, .737, (-.691,-.701,-.675,-.642,-.619,-.582,-.476,-.312,-.038)),
    (-.269, .675, .006, .743, (-.752,-.758,-.692,-.641,-.619,-.585,-.481,-.319,-.040)),
    (-.233, .674, .004, .748, (-.805,-.796,-.700,-.639,-.618,-.585,-.482,-.323,-.044)),
    (-.190, .669, .004, .752, (-.798,-.788,-.695,-.638,-.613,-.585,-.481,-.323,-.047)),
    (-.132, .665, .003, .762, (-.773,-.743,-.674,-.630,-.599,-.573,-.471,-.319,-.049)),
    (-.066, .661, .002, .770, (-.735,-.698,-.643,-.610,-.580,-.553,-.463,-.311,-.050)),
    (.012, .661, .000, .775, (-.701,-.670,-.623,-.584,-.547,-.521,-.448,-.301,-.051)),
    (.092, .663, .000, .783, (-.671,-.651,-.612,-.568,-.523,-.493,-.433,-.294,-.051)),
    (.176, .671, .000, .789, (-.657,-.644,-.613,-.566,-.517,-.491,-.432,-.292,-.047)),
    (.266, .677, .000, .790, (-.658,-.653,-.629,-.599,-.564,-.531,-.457,-.305,-.040)),
    (.356, .685, .000, .785, (-.680,-.675,-.664,-.647,-.623,-.579,-.479,-.316,-.028)),
    (.458, .689, .000, .772, (-.683,-.679,-.670,-.659,-.628,-.582,-.479,-.310,-.011)),
    (.562, .677, .000, .755, (-.672,-.667,-.659,-.646,-.612,-.562,-.457,-.284,.018)),
    (.682, .648, .000, .724, (-.625,-.621,-.614,-.597,-.562,-.509,-.410,-.226,.050)),
    (.800, .570, .000, .674, (-.530,-.525,-.517,-.497,-.459,-.399,-.310,-.144,.098)),
    (.899, .425, .000, .595, (-.385,-.382,-.375,-.355,-.316,-.259,-.188,-.052,.144)),
    (.968, .266, .000, .466, (-.195,-.193,-.190,-.177,-.147,-.103,-.043,.041,.189)),
    (.998, .124, .000, .321, (.018,.019,.021,.025,.039,.062,.092,.134,.190)),
)
REAR_FRACTIONS = (
    (.969,.280), (.866,.518), (.707,.719), (.500,.867),
    (.259,.969), (0,1),
)
MID = len(X_FRACTIONS) + len(REAR_FRACTIONS) - 1
RING_SIZE = MID * 2


# The lip and nose need close rows at the center, but the side of the skull
# should keep a continuous contour through those concentrations of edge loops.
CONTOUR_HEIGHTS = (
    -1.19, -1.09, -1.01, -.973, -.938, -.854, -.775, -.676,
    -.581, -.369, -.132, .092, .356, .562, .682, .800, .899, .968, .998,
)
CONTOUR = tuple(row for row in SECTIONS if row[0] in CONTOUR_HEIGHTS)


def smooth_contour(height, attribute):
    xs = CONTOUR_HEIGHTS
    ys = [attribute(value) for value in CONTOUR]
    i = min(len(xs) - 2, bisect_right(xs, height) - 1)
    span = xs[i+1] - xs[i]
    t = (height - xs[i]) / span

    def slope(j):
        a, b = max(0, j-1), min(len(xs)-1, j+1)
        return (ys[b]-ys[a])/(xs[b]-xs[a])

    return (
        (2*t**3 - 3*t*t + 1)*ys[i] + (-2*t**3 + 3*t*t)*ys[i+1]
        + (t**3 - 2*t*t + t)*span*slope(i) + (t**3 - t*t)*span*slope(i+1)
    )


def clamp(value):
    return max(0, min(1, value))


def eased_unit(value):
    t = clamp(value)
    return t*t*(3 - 2*t)


def skull_geometry():
    vertices = []
    faces = []
    eye_faces = []

    def add(point):
        vertices.append(point)
        return len(vertices) - 1

    for z, _, _, _, front in SECTIONS:
        width = smooth_contour(z, lambda row: row[1])
        jaw_lift = smooth_contour(z, lambda row: row[2])
        back = smooth_contour(z, lambda row: row[3])
        section = []
        for column, (x, depth) in enumerate(zip(X_FRACTIONS, front)):
            smooth = clamp((x-.19)/.38)
            y = depth*(1-smooth) + smooth*smooth_contour(z, lambda row: row[4][column])
            chin_lift = .090 * eased_unit((-.38-y)/.25) * eased_unit((-.64-z)/.31)
            section.append((width*x, y, z + jaw_lift*x**2.5 + chin_lift))
        side_depth = section[-1][1]
        section.extend((width*x*(1-.175*eased_unit((-.53-z)/.39)*t**.45),
                        side_depth + (back-side_depth)*t, z+jaw_lift*(1-.44*t))
                       for x, t in REAR_FRACTIONS)
        section.extend((-x, y, height) for x, y, height in reversed(section[1:-1]))
        for point in section:
            add(point)

    def index(row, column):
        return row * RING_SIZE + column % RING_SIZE

    def row_at(height):
        return next(i for i, row in enumerate(SECTIONS) if row[0] == height)

    eye = (row_at(-.066), row_at(.356), 2, 7)
    ear = (row_at(-.306), row_at(.266), 8, 11)

    def is_patch(row, column, patch):
        start, end, left, right = patch
        return start <= row < end and left <= column < right

    for row in range(len(SECTIONS) - 1):
        for column in range(RING_SIZE):
            face_side = min(column, RING_SIZE - 1 - column)
            if any(is_patch(row, face_side, p) for p in (eye, ear)):
                continue
            faces.append((index(row,column), index(row,column+1),
                          index(row+1,column+1), index(row+1,column)))
    neck_cap = add((0,.108,-1.19))
    for column in range(RING_SIZE):
        faces.append((index(0,column), index(0,column+1), neck_cap))
    summit = add((0, .193, 1.025))
    for column in range(RING_SIZE):
        row = len(SECTIONS) - 1
        faces.append((index(row,column), index(row,column+1), summit))

    def join_loops(outer, inner):
        for i, start in enumerate(outer):
            next_index = (i + 1) % len(outer)
            faces.append((start, outer[next_index], inner[next_index], inner[i]))

    def opening(patch, side):
        bottom, top, left, right = patch
        nodes = [(bottom, c) for c in range(left, right)]
        nodes += [(r, right) for r in range(bottom, top)]
        nodes += [(top, c) for c in range(right, left, -1)]
        nodes += [(r, left) for r in range(top, bottom, -1)]
        indices = [index(r, side * c) for r,c in nodes]
        angles = [math.atan2(2*(r-bottom)/(top-bottom)-1, 2*(c-left)/(right-left)-1)
                  for r,c in nodes]
        return indices, angles

    for side in (1, -1):
        outer, angles = opening(eye, side)
        lid = []
        for theta in angles:
            u, v = math.cos(theta), math.sin(theta)
            x = .365 + .207 * u
            # A long upper arc and shallower lower line, with neutral canthi.
            z = .137 + .031*u + (.093 if v >= 0 else .064)*v*(1-.09*u)
            lid.append((side*x, eye_depth(x)-.008, z))
        transition = []
        inner_edge = []
        for index_, final in zip(outer, lid):
            x, y, z = vertices[index_]
            xx, yy, zz = final
            # Contiguous orbital walls give the eye a seat in the cheek/brow.
            transition.append(add((.39*x + .61*xx, .40*y + .60*yy - .004,
                                   .39*z + .61*zz)))
            inner_edge.append(add(final))
        join_loops(outer, transition)
        join_loops(transition, inner_edge)
        inset = [add((.96*x + .04*side*.365, y+.012, .93*z+.07*.137)) for x,y,z in lid]
        eye_plane = [add((.49*x + .51*side*.365, eye_depth(abs(.49*x + .51*side*.365)),
                          .49*z+.51*.137)) for x,_,z in lid]
        join_loops(inner_edge, inset)
        eye_start = len(faces)
        join_loops(inset, eye_plane)
        eye_center = add((side*.365, eye_depth(.365)-.004, .137))
        for i, edge in enumerate(eye_plane):
            faces.append((edge, eye_plane[(i+1) % len(eye_plane)], eye_center))
        eye_faces.extend(range(eye_start, len(faces)))

        # Integrate a modest ear silhouette into the skull's side.
        outer, angles = opening(ear, side)
        helix, concha = [], []
        for theta in angles:
            u, v = math.cos(theta), math.sin(theta)
            z = -.034 + .228*v
            y = .102 + .124*u + .062*v
            x = .768 + .028*v + .013*u
            helix.append(add((side*x, y, z)))
            concha.append(add((side*(x-.050), .107+.071*u+.035*v, -.035+.136*v)))
        join_loops(outer, helix)
        join_loops(helix, concha)
        ear_basin = add((side*.695, .102, -.034))
        for i, edge in enumerate(concha):
            faces.append((edge, concha[(i+1) % len(concha)], ear_basin))

    return vertices, faces, eye_faces


def eye_depth(x):
    # Neutral clay seat behind the rim, without a separate protruding globe.
    offset = x - .365
    return -.611 + .39*offset + .96*offset*offset


def build(workspace, output, renders):
    bpy.ops.wm.open_mainfile(filepath=str(workspace))
    scene = bpy.context.scene
    group = bpy.data.collections["Head Geometry"]
    assert not group.objects

    vertices, faces, eye_faces = skull_geometry()
    mesh = bpy.data.meshes.new("VIYA head control mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=True)
    for name, value in (("Clay", .64), ("Inset eye guides", .52)):
        material = bpy.data.materials.new(name)
        material.diffuse_color = (value, value, value, 1)
        mesh.materials.append(material)
    for index in eye_faces:
        mesh.polygons[index].material_index = 1
    mid = bmesh.new()
    mid.from_mesh(mesh)
    # Remove only unused grid points inside the replaced eye and ear patches.
    bmesh.ops.delete(mid, geom=[v for v in mid.verts if not v.link_edges], context="VERTS")
    bmesh.ops.recalc_face_normals(mid, faces=list(mid.faces))
    mid.to_mesh(mesh)
    mid.free()
    head = bpy.data.objects.new("VIYA | new neutral head", mesh)
    group.objects.link(head)
    for face in mesh.polygons:
        face.use_smooth = True
    smooth = head.modifiers.new("Subdivision for review", "SUBSURF")
    smooth.levels = 2
    smooth.render_levels = 3

    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    bpy.context.view_layer.objects.active = head
    scene.frame_set(1)
    for camera in (marker.camera for marker in scene.timeline_markers):
        # The original images remain embedded. Toggle camera backgrounds to compare.
        camera.data.show_background_images = False
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.studiolight_rotate_z = 0
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.show_cavity = False
    scene.display.shading.show_shadows = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 560
    scene.render.resolution_y = 560
    notes = bpy.data.texts.get("B-03-03 | Read Me")
    notes.clear()
    notes.write(
        "VIYA B-03-03 | neutral clay head study\n"
        "A new editable control mesh in Head Geometry with a shallow clay eye seat.\n"
        "Select timeline camera markers for the fixed turns. The original drawings remain "
        "packed in camera backgrounds; toggle Background Images on a reference camera.\n"
        "Evaluate front cheek width, both three-quarter jaw transitions and nose/lip/chin depth.\n"
        "This file is a form study before hair, color and final eyes.\n"
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    renders.mkdir(exist_ok=True, parents=True)
    for marker in sorted(scene.timeline_markers, key=lambda item: item.frame):
        scene.frame_set(marker.frame)
        scene.render.filepath = str(renders / f"view_{marker.frame:03}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    paths = [Path(arg).resolve() for arg in sys.argv[sys.argv.index("--")+1:]]
    build(*paths)
