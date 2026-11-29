"""Authored crown, fringe and wavy hair groups for the VIYA neutral bust.

One detached collection, one swatch-based material. Each broad lock is a solid
ribbon with a shaped cross section; all geometry remains editable.
"""

import math

import bpy
from mathutils import Vector


# A color in sRGB for the viewport and a linear equivalent for the shader.
def _linear(rgb):
    return tuple((v / 12.92 if v < 0.04045 else ((v + .055) / 1.055) ** 2.4)
                 for v in rgb)


def _color(value):
    return _linear(tuple(int(value[i:i+2], 16) / 255 for i in (0, 2, 4)))


def _hair_material():
    mat = bpy.data.materials.new("VIYA • espresso / chestnut locks")
    mat.diffuse_color = (*_color("422930"), 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .57
    shader.inputs["Specular IOR Level"].default_value = .20
    pigment = nodes.new("ShaderNodeVertexColor")
    pigment.layer_name = "Lock pigment"
    mat.node_tree.links.new(pigment.outputs["Color"], shader.inputs["Base Color"])
    return mat


def _object(name, vertices, faces, colors, collection, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    values = mesh.color_attributes.new(name="Lock pigment", type="FLOAT_COLOR", domain="POINT")
    values.data.foreach_set("color", [channel for rgb in colors for channel in (*rgb, 1)])
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


# The skull is wider above the ears and quite flat towards the forehead.
_SKULL = [
    (.37, .58, -.63, .59), (.55, .65, -.75, .67),
    (.85, .765, -.80, .79), (1.10, .79, -.76, .86), (1.40, .80, -.80, .87),
    (1.65, .77, -.75, .84), (1.85, .68, -.63, .72), (2.00, .53, -.48, .59),
    (2.12, .34, -.31, .40), (2.20, 0.0, .05, .05),
]


def _skull(z):
    for (za, *a), (zb, *b) in zip(_SKULL, _SKULL[1:]):
        if z <= zb:
            u = max(0., (z-za)/(zb-za))
            return tuple(va + (vb-va)*u for va, vb in zip(a, b))
    return _SKULL[-1][1:]


def _crown_point(phi, h, shell=.064):
    # Offset the silhouette horizontally near the ear and vertically over the top.
    width, front, back = _skull(h)
    rise = min(1., max(0., (h - .9) / 1.3))
    s, c = math.sin(phi), math.cos(phi)
    off = shell * max(0., width/.8) ** .55
    f = math.copysign(abs(c) ** (.83 if c >= 0 else 1.04), c)
    return Vector(((width + off) * math.copysign(abs(s) ** (.91 if c >= 0 else 1.), s),
                   .045 - ((.045-front if c >= 0 else back-.045) + off)*f,
                   h + rise * shell))


def _cap(collection, material):
    verts, faces, colors = [], [], []
    rings, around = 42, 112
    base = _color("392329")
    for row in range(rings):
        u = row/rings
        for j in range(around):
            a = j/around*math.tau
            c = math.cos(a)
            edge = .59 + 1.14 * (max(0., (c+1.)*.5) ** 1.85)
            edge += .035 * math.sin(3*a + .3) + .025 * math.cos(5*a -.1)
            # Expose a gently diagonal, higher hairline under the sweeping banks.
            # The narrow part is an opening, not a dark painted-on triangle.
            front_angle = math.atan2(math.sin(a + .045), math.cos(a + .045))
            edge += .355 * math.exp(-(front_angle/.51)**2)
            # Cosine interpolation at the rounded crown avoids a long cone at the pole.
            h = edge + (2.20-edge) * math.sin(u*math.pi*.5)
            verts.append(_crown_point(a, h))
            shade = .88 + .09*u + .035*math.sin(a*9 + .55*u)
            colors.append(tuple(v*shade for v in base))
            if row:
                last = (row-1)*around
                faces.append((last+j, last+(j+1)%around, last+around+(j+1)%around, last+around+j))
    pole = len(verts)
    verts.append((0,.045,2.265))
    colors.append(base)
    for j in range(around):
        faces.append(((rings-1)*around+j, (rings-1)*around+(j+1)%around, pole))
    return _object("Hair • fitted crown", verts, faces, colors, collection, material)


def _catmull(a, b, c, d, t):
    return .5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)


_SWATCH = [_color(c) for c in ("38232a", "442b30", "482d32", "4c3034", "543639")]
_RIDGE = _color("795554")


def _lock(name, path, normal, shade, collection, material):
    """path = (x,y,z,half width,half thickness) knots. normal is outward."""
    # The wide section is lens-shaped and grooved. A sharp ridge placed off
    # centre, turning gradually along the lock, breaks the flat ribbon highlight.
    knots = [tuple(p) for p in path]
    steps = 8
    pts = []
    for i in range(len(knots)-1):
        aa, bb = knots[max(0,i-1)], knots[i]
        cc, dd = knots[i+1], knots[min(len(knots)-1,i+2)]
        for k in range(steps):
            pts.append([_catmull(*vs, k/steps) for vs in zip(aa, bb, cc, dd)])
    pts.append(knots[-1])
    verts, faces, colors = [], [], []
    outline = [(u,1) for u in (-1.,-.94,-.77,-.56,-.38,-.22,-.09,.09,.22,.39,.55,.75,.91,1.)]
    outline += [(u,-1) for u in (.85,.54,.18,-.18,-.55,-.85)]
    count = len(outline)
    n_hint = Vector(normal).normalized()
    main = _SWATCH[shade]
    total = len(pts)
    previous_width = None
    for i, frame in enumerate(pts):
        p = Vector(frame[:3])
        axis = Vector(pts[min(total-1,i+1)][:3])-Vector(pts[max(0,i-1)][:3])
        axis.normalize()
        up = max(0., min(1., (p.z-1.48)/.75))
        surface = (n_hint + Vector((0,0,2.4*up*up))).normalized()
        width_axis = axis.cross(surface).normalized()
        if width_axis.length < .01:
            width_axis = previous_width or Vector((1,0,0))
        if previous_width is not None and width_axis.dot(previous_width)<0:
            width_axis = -width_axis
        normal_axis = width_axis.cross(axis).normalized()
        previous_width = width_axis
        width, depth = max(.002, frame[3]), max(.0018, frame[4])
        along = i/(total-1)
        ridge = -.18 + .16*math.sin(math.pi*(along*1.23 + shade*.055))
        for side, outward in outline:
            barrel = max(0,1-side*side)**.64
            strip = math.exp(-((side-ridge)/.32)**2)
            groove = math.exp(-((side+.55+.04*math.sin(along*3))/.13)**2)
            relief = barrel*(.76+.38*strip-.18*groove) if outward>0 else -.68*barrel
            verts.append(p + width_axis*width*side + normal_axis*depth*relief)
            glint = (.14 if outward>0 else .0)*strip*(.24+.76*math.sin(along*math.pi)**.8)
            dark = 1-.22*abs(side)**4-.1*groove if outward>0 else .72
            colors.append(tuple(a*dark*(1-glint)+b*glint for a,b in zip(main,_RIDGE)))
        if i:
            start = (i-1)*count
            for j in range(count):
                faces.append((start+j, start+(j+1)%count, start+count+(j+1)%count, start+count+j))
    faces.extend([tuple(reversed(range(count))),
                  tuple((total-1)*count+j for j in range(count))])
    return _object("Hair • "+name, verts, faces, colors, collection, material)


def _sweep(name, s, coords, n, shade, collection, material):
    if name in ("parted forelock", "fringe edge", "part accent"):
        # Lower fringe follows the forehead rather than hovering in front of it.
        # At high camera angles a forward-standing lock can obscure both the
        # eyebrow and eye despite clearance in the orthographic front.
        adjusted = []
        for x,y,z,w,d in coords:
            along = min(1., max(0., (2.10-z)/.58))
            lift = .142 if s < 0 else .095
            adjusted.append((x+.045*along, y+.155*along, z+lift*along,
                             w*(1-.17*along), d*(1-.14*along)))
        coords = adjusted
    return _lock(name + (" R" if s>0 else " L"),
                 [(x*s,y,z,w,d) for x,y,z,w,d in coords],
                 (n[0]*s,n[1],n[2]),shade,collection,material)


def _fringe(s, collection, material):
    right = s > 0
    # Forehead curl lifts away from the centre part, then sweeps around the temples.
    coords = [
        (.045,-.36,2.139,.028,.020), (.115,-.45,2.187,.105,.056),
        (.275,-.615,2.115,.164,.093), (.392,-.746,1.954,.211,.102),
        (.452,-.822,1.743,.220,.094), (.518,-.846,1.535,.202,.082),
        (.647,-.789,1.354,.159,.068), (.786,-.701,1.223,.116,.053),
        (.878,-.66,1.183,.068,.037), (.959,-.623,1.192,.003,.003)]
    if right:
        coords = [(x+(.06 if 2<i<7 else 0), y+.017, z+(.081 if 3<i<9 else .017),w*(1.03 if i>3 else 1),d)
                  for i,(x,y,z,w,d) in enumerate(coords)]
    _sweep("parted forelock",s,coords,(.36,-.9,.26),3 if right else 2,collection,material)
    # Narrow front lip of the fringe. Its terminal curl turns toward the cheekbone.
    coords = [(.045,-.40,2.17,.020,.012),(.16,-.53,2.16,.066,.027),
              (.31,-.70,2.05,.085,.043),(.39,-.815,1.84,.092,.041),
              (.423,-.884,1.66,.095,.043),(.485,-.903,1.49,.081,.033),
              (.599,-.865,1.34,.062,.029),(.695,-.806,1.253,.038,.022),
              (.744,-.783,1.216,.002,.002)]
    if right:
        coords = [(x+(.05 if i>=4 else 0), y+.017, z+(.095 if i>=3 else .023),w,d)
                  for i,(x,y,z,w,d) in enumerate(coords)]
    _sweep("fringe edge",s,coords,(.3,-1,.19),4,collection,material)
    # Crown-side transition sweeps from the part over the ear and into the back.
    coords = [(.024,-.07,2.228,.045,.022),(.214,-.25,2.224,.155,.062),
              (.417,-.405,2.124,.215,.09),(.625,-.50,1.955,.218,.103),
              (.77,-.474,1.738,.208,.096),(.858,-.379,1.503,.207,.106),
              (.925,-.242,1.286,.167,.087),(.979,-.125,1.163,.097,.063),
              (1.026,-.042,1.156,.005,.004)]
    _sweep("temple sweep",s,coords,(.68,-.62,.27),2 if right else 3,collection,material)
    # A looped face-framing wave; the eyes remain open at every point.
    coords = [(.49,-.456,1.99,.111,.053),(.714,-.514,1.772,.132,.067),
              (.838,-.527,1.494,.127,.065),(.847,-.568,1.238,.128,.065),
              (.811,-.572,.964,.131,.068),(.832,-.535,.731,.142,.075),
              (1.013,-.365,.498,.155,.075),(1.092,-.223,.286,.122,.062),
              (1.045,-.185,.103,.079,.041),(.943,-.202,.061,.041,.023),
              (.90,-.223,.107,.002,.002)]
    if not right:
        coords = [(x, y, z-(.09*(i-4)/6 if i>4 else 0),w,d) for i,(x,y,z,w,d) in enumerate(coords)]
    _sweep("cheek wave",s,coords,(.82,-.56,.10),3,collection,material)


def _mantle(s, collection, material):
    # Angular positions travel out from the sagittal part on either side of the
    # head. A few large overlaps read as a single coiffure down to the shoulders.
    # (departure angle, front/back fall, peak flare x, length, base width)
    groups = [(1.43,.12,1.16,-1.14,.252),(1.75,.32,1.39,-1.38,.292),
              (2.08,.55,1.29,-1.54,.285),(2.40,.79,1.16,-1.48,.286),
              (2.71,.91,.91,-1.64,.285),(3.00,.98,.53,-1.61,.267)]
    for j,(angle,fall,flare,end,wide) in enumerate(groups):
        asym = (s+1)*.5
        end += .07*math.sin(j*1.7+s)
        cl = []
        for t,h,w,d in [(0.,2.191,.012,.010),(.2,2.165,.100,.025),
                         (.43,2.06,.178,.058),(.68,1.90,.215,.07),
                         (.86,1.67,.244,.080),(1.,1.40,wide,.091)]:
            phi = angle + .13*(1-t) + .025*asym
            p = _crown_point(phi, h, .083+.013*(j%3))
            # These waves depart at staggered points on a long sagittal part.
            # A single pole shared by all locks would radiate like a rosette.
            shift = max(0., 1.-t/.89)
            part_y = (-.37,-.235,-.075,.12,.29,.46)[j]
            p.y += (part_y-.045)*shift
            if shift:
                skull_z = 1.40+.80*math.sqrt(max(0.,1.-(p.x/.82)**2-((p.y-.045)/.84)**2))
                p.z = (1-shift)*p.z+shift*(skull_z+.068)
            cl.append((p.x, p.y, p.z, w, d))
        px,py = cl[-1][0:2]
        sway = math.sin(j*1.36+s*.49)
        bend = .08*sway
        cl += [(px+.060, py+.06,1.12,wide*1.06,.098),
               (px+.115, py+.11,.80,wide*1.04,.105),
               (px+.15+bend, (py+fall)*.5+.135,.49,wide*1.13,.100),
               (px+.13+bend, fall+.165,.19,wide*1.19,.103),
               ((flare+px)*.5,fall+.195,-.10,wide*1.16,.101),
               (flare-.044,fall+.171,-.44,wide*1.05,.096),
               (flare+.104+.05*sway,fall+.125,-.75,wide*.87,.082),
               (flare+.111+(.03 if j%2 else -.08),fall+.07,-.99,wide*.66,.061),
               (flare-.045-.105*(j%2),fall+.038,end+.16,wide*.40,.043),
               (flare-.215-.075*sway,fall+.055,end+.035,wide*.19,.023),
               (flare-.272-.066*sway,fall+.09,end+.084,.003,.003)]
        _sweep("mantle %02d"%(j+1),s,cl,(math.sin(angle),-math.cos(angle),.10),
               (1,2,1,0,2,1)[j],collection,material)
    # An outward wave below the ears brings movement into the front silhouette.
    # The opposite side opens sooner and folds in a little higher.
    cl = [(.71,.024,1.69,.13,.063),(.85,.004,1.49,.156,.08),
          (.907,-.074,1.214,.149,.08),(.92,-.116,.903,.166,.084),
          (1.015,-.151,.62,.167,.08),(1.192,-.151,.382,.162,.078),
          (1.264,-.188,.145,.155,.087),(1.196,-.311,-.088,.149,.070),
          (1.046,-.455,-.318,.142,.069),(1.012,-.53,-.562,.13,.067),
          (1.103,-.594,-.782,.105,.058),(1.254,-.55,-.901,.069,.039),
          (1.357,-.474,-.873,.033,.024),(1.385,-.386,-.794,.003,.003)]
    if s<0:
        cl=[(x+.075*math.sin(i/3),y-.12*max(0,(i-5)/9),z-.18*max(0,(i-5)/9),w,d)
            for i,(x,y,z,w,d) in enumerate(cl)]
    _sweep("shoulder curl",s,cl,(.82,-.5,.1),2,collection,material)


def _rear_layers(collection, material):
    # Offset from the sagittal part as in the front study. Two broader waves
    # bridge the nape; their staggered free ends avoid a rigid central notch.
    for s in (-1,1):
        coords = [(.044,.16,2.20,.041,.021),(.127,.357,2.179,.137,.057),
                  (.215,.544,2.101,.195,.08),(.285,.72,1.924,.222,.089),
                  (.295,.867,1.657,.231,.091),(.224,.948,1.354,.239,.103),
                  (.147,.989,1.075,.255,.095),(.124,1.019,.788,.268,.101),
                  (.185,1.083,.484,.276,.104),(.293,1.147,.178,.284,.106),
                  (.334,1.171,-.127,.264,.099),(.264,1.192,-.435,.243,.084),
                  (.091,1.201,-.704,.214,.077),(-.024,1.173,-.944,.165,.064),
                  (.012,1.117,-1.173,.128,.049),(.122,1.054,-1.366,.081,.033),
                  (.208,1.008,-1.399,.044,.025),(.24,.976,-1.354,.003,.003)]
        if s<0:
            coords=[(x+.055,y-.16*max(0,(i-5)/12),z-.17*max(0,(i-4)/13),w,d)
                    for i,(x,y,z,w,d) in enumerate(coords)]
        _sweep("nape wave",s,coords,(.17,.99,.1),3 if s>0 else 1,collection,material)

    # Two low banks conceal the radial junctions of the larger locks at the
    # crown. The dividing line curves towards the back as in the rear study.
    for s in (-1,1):
        crown = []
        for i,(y, w, thick) in enumerate([
                (-.54,.018,.012),(-.415,.064,.030),(-.275,.096,.040),
                (-.12,.115,.044),(.04,.124,.047),(.205,.130,.048),
                (.36,.110,.041),(.48,.076,.031),(.56,.033,.020),
                (.60,.003,.003)]):
            part = -.025 + .044*math.sin(i*.60+.1)
            x = part + s*(w*.78+.012)
            skull_z = 1.4+.8*math.sqrt(max(0.,1-(x/.82)**2-((y-.045)/.84)**2))
            crown.append((x,y,skull_z+.090,w,thick))
        _lock("crown part "+("R" if s>0 else "L"),crown,
              (.18*s,-.02,1),2 if s>0 else 3,collection,material)

    # At the hairline a left-hand curl crosses the part diagonally. It narrows
    # into a cheek-side point; its placement leaves the eye opening free.
    fringe=[(-.009,-.46,2.095,.018,.015),(.022,-.55,2.154,.087,.052),
            (.125,-.623,2.161,.106,.051),(.261,-.74,2.024,.116,.066),
            (.333,-.844,1.814,.113,.064),(.360,-.91,1.608,.109,.051),
            (.432,-.93,1.437,.092,.044),(.564,-.859,1.293,.067,.036),
            (.652,-.787,1.185,.036,.021),(.663,-.755,1.123,.003,.003)]
    _sweep("part accent",-1,fringe,(.38,-.93,.18),3,collection,material)
    # The fine hairline grows away from a short, off-centre part; layered tips
    # frame a sliver of forehead instead of tracing one thick straight border.
    for s in (-1,1):
        bank = [(-.009,-.37,2.142,.024,.013),(.009,-.44,2.128,.060,.023),
                (.039,-.53,2.083,.080,.030),(.082,-.607,2.013,.083,.034),
                (.154,-.672,1.925,.076,.031),(.238,-.715,1.839,.062,.025),
                (.316,-.756,1.758,.045,.020),(.379,-.770,1.674,.026,.012),
                (.396,-.765,1.617,.002,.002)]
        if s>0:
            bank=[(x+.023,y+.009,z+.047*math.sin(i*.34),w*.9,d)
                  for i,(x,y,z,w,d) in enumerate(bank)]
        _sweep("hairline sweep",s,bank,(.21,-.89,.38),2 if s<0 else 3,collection,material)


def build_hair():
    """Build a removable/editable grouped hair piece and return its collection."""
    hair = bpy.data.collections.new("VIYA | Hair • flowing waves")
    bpy.context.scene.collection.children.link(hair)
    material = _hair_material()
    _cap(hair,material)
    for s in (-1,1):
        _mantle(s,hair,material)
        _fringe(s,hair,material)
    _rear_layers(hair,material)
    return hair
