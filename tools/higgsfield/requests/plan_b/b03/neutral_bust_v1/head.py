"""Viya's neutral head study, authored in object space. Front is negative Y."""
import math
from functools import lru_cache

import bpy
import bmesh

PI = math.pi
TAU = math.tau

# z, half width, front and back of each horizontal section of the head.
SECTIONS = (
    (0.00, .015, -.52, -.49), (.04, .13, -.60, -.35),
    (.12, .285, -.65, -.16), (.24, .423, -.70, .12),
    (.37, .535, -.715, .38), (.55, .65, -.748, .65),
    (.72, .725, -.768, .75), (.85, .767, -.778, .80),
    (1.10, .793, -.761, .856), (1.4, .802, -.785, .873),
    (1.65, .77, -.755, .839), (1.85, .68, -.632, .73),
    (2.00, .533, -.484, .586), (2.12, .349, -.303, .395),
    (2.18, .192, -.142, .242), (2.20, .016, .034, .066),
)
EYE_X, EYE_Z = .384, 1.067
EYE_RX, EYE_RY, EYE_RZ = .290, .175, .186
SKIN_COLOR = 'f1bcb0'


def srgb(hex_value):
    def linear(channel):
        value = int(channel, 16) / 255
        return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
    return tuple(linear(hex_value[i:i + 2]) for i in (0, 2, 4)) + (1,)


def material(name, color, spec=.24, rough=.63):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.diffuse_color = srgb(color)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs['Base Color'].default_value = srgb(color)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Specular IOR Level'].default_value = spec
    return m


def mesh_object(name, vertices, faces, mat, recalc=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return obj


@lru_cache(maxsize=4096)
def section(z):
    # Shape-preserving cubic between artist-defined sections.
    i = next((j for j in range(len(SECTIONS)-1) if SECTIONS[j+1][0] >= z), len(SECTIONS)-2)
    a, b = SECTIONS[i:i+2]
    h = b[0]-a[0]
    t = min(1, max(0, (z-a[0])/h))
    def slope(k, n):
        if k == 0 or k == len(SECTIONS)-1:
            return (b[n]-a[n])/h
        v0, v1, v2 = SECTIONS[k-1:k+2]
        g0, g1 = v1[0]-v0[0], v2[0]-v1[0]
        s0, s1 = (v1[n]-v0[n])/g0, (v2[n]-v1[n])/g1
        if s0*s1 <= 0:
            return 0
        return 3*(g0+g1)/((2*g1+g0)/s0+(g1+2*g0)/s1)
    return tuple((2*t**3-3*t*t+1)*a[n]+(t**3-2*t*t+t)*h*slope(i,n)
                 +(-2*t**3+3*t*t)*b[n]+(t**3-t*t)*h*slope(i+1,n) for n in (1,2,3))


def bell(x, width):
    return math.exp(-.5*(x/width)**2)


def base_front(x, z):
    width, front, back = section(z)
    t = min(1, abs(x)/width)
    ymid = (back+front)*.5
    exponent = 2.30 + .31 * bell(z-1.02,.51)
    base = ymid + (front-ymid)*max(0,1-t**exponent)**(1/exponent)
    # Structural planes. Positive depths advance a region toward the viewer.
    a = abs(x)
    depth = (.072 * bell(a-.48, .215)*bell(z-.855, .165)
             - .026 * bell(a-.41,.21)*bell(z-1.091,.082)
             + .055 * bell(a-.35,.245)*bell(z-1.30,.105)
             - .025 * bell(a-.53,.15)*bell(z-.54,.19)
             + .060 * bell(x,.265)*bell(z-.487,.135)
             + .054 * bell(x,.19)*bell(z-.194,.087))
    # Broad radix to tapered bridge, rounded tip and paired alae. These are
    # depths on the cranium itself, retaining a continuous profile in rotation.
    depth += (.085*bell(x,.110)*bell(z-1.016,.208)
              + .117*bell(x,.078)*bell(z-.877,.144)
              + .120*bell(x,.085)*bell(z-.773,.070)
              + .041*bell(a-.101,.047)*bell(z-.751,.046)
              + .026*bell(x,.038)*bell(z-.708,.035)
              - .012*bell(x,.089)*bell(z-.675,.031))
    depth += (.028*bell(a-.066,.045)*bell(z-.467,.024)
              + .043*bell(x,.117)*bell(z-.401,.029)
              - .013*bell(x,.11)*bell(z-.329,.027))
    return base - depth*(1-t**5)


def eye_front(x, z):
    """Anterior surface of an obliquely seated stylized globe, x unsigned."""
    dx, dz = x-EYE_X, z-EYE_Z
    q = 1-(dx/EYE_RX)**2-(dz/EYE_RZ)**2
    if q < 0:
        return None
    return -.645 + .38*dx - EYE_RY*math.sqrt(q)


def aperture(angle):
    c, s = math.cos(angle), math.sin(angle)
    x = EYE_X+.244*c
    arch = max(0,1-c*c)**.68
    z = EYE_Z+.024*c
    if s > 0:
        z += .069*arch*(1-.20*c)
    else:
        z -= .069*arch*(1+.13*c)
    return x, z


def cranium(skin):
    vertices, faces = [], []
    def add(co):
        vertices.append(co)
        return len(vertices)-1
    # The temporal patches in this topology are replaced by eyelid annuli.
    z_values = sorted(set([round(i*.025,4) for i in range(89)]+[.04,.12,2.18]))
    na = 144
    inner_u, outer_u = 2, 25
    z_low, z_high = z_values.index(.825), z_values.index(1.325)
    rings = []
    for z in z_values:
        rx, fr, bk = section(z)
        ymid = (fr+bk)*.5
        ring = []
        for ia in range(na):
            t = TAU*ia/na
            x = rx*math.sin(t)
            if math.cos(t) >= 0:
                y = base_front(x,z)
            else:
                y = ymid - (bk-ymid)*math.cos(t)
            ring.append(add((x,y,z)))
        rings.append(ring)
    for iz in range(len(rings)-1):
        for ia in range(na):
            in_eye = inner_u <= ia < outer_u or na-outer_u <= ia < na-inner_u
            if z_low <= iz < z_high and in_eye:
                continue
            ib = (ia+1)%na
            faces.append((rings[iz][ia],rings[iz][ib],rings[iz+1][ib],rings[iz+1][ia]))
    for idx, rev in ((0,True),(-1,False)):
        ring = rings[idx]
        co = [sum(vertices[n][k] for n in ring)/na for k in range(3)]
        cap = add(co)
        for j in range(na):
            a,b = ring[j],ring[(j+1)%na]
            faces.append((a,cap,b) if rev else (a,b,cap))
    for sign in [-1,1]:
        perimeter = ([(i,z_low) for i in range(inner_u,outer_u)]
                     +[(outer_u,j) for j in range(z_low,z_high)]
                     +[(i,z_high) for i in range(outer_u,inner_u,-1)]
                     +[(inner_u,j) for j in range(z_high,z_low,-1)])
        outer = [rings[j][(sign*i)%na] for i,j in perimeter]
        rim = []
        for idx in outer:
            xp,yp,zp = vertices[idx]
            theta = math.atan2((zp-EYE_Z)/.25,(abs(xp)-EYE_X)/.345)
            x,z = aperture(theta)
            rim.append((x,z,theta))
        prev = outer
        for j in range(1,12):
            f = 1-j/11
            new = []
            for idx,(x0,z0,theta) in zip(outer,rim):
                x1,_,z1 = vertices[idx]
                x = x0+(abs(x1)-x0)*f
                z = z0+(z1-z0)*f
                by = base_front(x,z)
                ey = eye_front(x,z)
                rim_y = eye_front(x0,z0)-.009
                # C1 transition from skin to upper/lower lids, keeping the
                # eyeball entirely behind the curved thickness of each rim.
                y = by + (rim_y-base_front(x0,z0))*(1-f)**2
                if ey is not None:
                    y=min(y, ey-.006-.012*math.sin(PI*f))
                new.append(add((sign*x,y,z)))
            for k in range(len(new)):
                l=(k+1)%len(new)
                faces.append((prev[k],prev[l],new[l],new[k]))
            prev = new
        inner = []
        for x,z,theta in rim:
            y=eye_front(x,z)
            inner.append(add((sign*(EYE_X+(x-EYE_X)*.986),y+.014,EYE_Z+(z-EYE_Z)*.975)))
        for k in range(len(inner)):
            l=(k+1)%len(inner)
            faces.append((prev[k],prev[l],inner[l],inner[k]))
    # Cull unused rectangular-patch interior grid points without changing
    # neighboring vertex positions or the eye-rim loops.
    active=sorted({i for face in faces for i in face})
    ix={v:j for j,v in enumerate(active)}
    obj=mesh_object('Face | neutral head and eyelid rims',[vertices[i] for i in active],
                    [tuple(ix[k] for k in f) for f in faces],skin,True)
    # Object-space warm flush and eye shadow. This palette follows the
    # editable head and contains no image or directional surface projection.
    face_skin=skin.copy()
    face_skin.name='Viya | skin with painted accents'
    obj.data.materials[0]=face_skin
    attr=obj.data.color_attributes.new(name='Skin pigment',type='FLOAT_COLOR',domain='POINT')
    color_node=face_skin.node_tree.nodes.new('ShaderNodeVertexColor')
    color_node.layer_name=attr.name
    face_skin.node_tree.links.new(color_node.outputs['Color'],
                                  face_skin.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    rose=srgb('e39492')
    lid_tint=srgb('ab7376')
    skin_rgb=srgb(SKIN_COLOR)
    palette=[]
    for vertex in obj.data.vertices:
        x,y,z=vertex.co
        front_weight=max(0,min(1,(-y-.15)/.43))
        cheek=.45*bell(abs(x)-.51,.16)*bell(z-.843,.107)
        nose=.16*bell(x,.12)*bell(z-.764,.063)
        eye_top=EYE_Z+.112+.02*(abs(x)-EYE_X)
        lid=.52*bell(abs(x)-EYE_X,.155)*bell(z-eye_top,.049)
        warm=(cheek+nose)*front_weight
        shaded=lid*front_weight
        palette.extend(tuple((skin_rgb[c]*(1-warm)+rose[c]*warm)*(1-shaded)+lid_tint[c]*shaded
                             for c in range(3))+(1,))
    attr.data.foreach_set('color',palette)
    obj['apertures']='Two open eyes with concentric editable rims; neutral study, deformation untested'
    return obj


def globe(sign, side, mat):
    verts, faces = [], []
    cols=64
    # True ellipsoid mesh behind the aperture; no flattened source art.
    for j in range(1,32):
        lat=-PI*.5+PI*j/32
        for i in range(cols):
            lon=TAU*i/cols
            dx=EYE_RX*math.cos(lat)*math.cos(lon)
            x=EYE_X+dx
            y=-.645+.38*dx+EYE_RY*math.cos(lat)*math.sin(lon)
            verts.append((sign*x,y,EYE_Z+EYE_RZ*math.sin(lat)))
    for row in range(30):
        for i in range(cols):
            a=row*cols+i; b=row*cols+(i+1)%cols
            faces.append((a,b,b+cols,a+cols))
    low=len(verts); verts.append((sign*EYE_X,-.645,EYE_Z-EYE_RZ))
    high=len(verts); verts.append((sign*EYE_X,-.645,EYE_Z+EYE_RZ))
    for i in range(cols):
        j=(i+1)%cols
        faces.append((low,i,j))
        faces.append((high,30*cols+j,30*cols+i))
    return mesh_object('Eye white | '+side,verts,faces,mat,True)


def eye_disc(name, sign, cx, cz, rx, rz, mat, offset, pigment=False):
    verts, faces, colors = [], [], []
    def point(u,v):
        x=cx+rx*u; z=cz+rz*v
        y=eye_front(x,z)-offset
        verts.append((sign*x,y,z))
        if pigment:
            radius=math.hypot(u,v)
            light=max(0,min(1,.45-.62*v+.055*math.cos(11*math.atan2(v,u))))
            dark=(.018,.004,.010,1); amber=(.215,.061,.047,1)
            rim=max(0, min(1, (1-radius)/.145))
            colors.append(tuple((dark[k]*(1-light)+amber[k]*light)*(.22+.78*rim) for k in range(3))+(1,))
    point(0,0)
    ns=64
    for j in range(1,11):
        for i in range(ns):
            r=j/10; t=TAU*i/ns
            point(r*math.cos(t),r*math.sin(t))
    for i in range(ns):
        faces.append((0,1+i,1+(i+1)%ns))
    for j in range(9):
        for i in range(ns):
            a=1+j*ns+i; b=1+j*ns+(i+1)%ns
            faces.append((a,a+ns,b+ns,b))
    obj=mesh_object(name,verts,[f if sign>0 else tuple(reversed(f)) for f in faces],mat)
    if pigment:
        attr=obj.data.color_attributes.new(name='Iris pigment',type='FLOAT_COLOR',domain='POINT')
        attr.data.foreach_set('color',[v for color in colors for v in color])
    return obj


def ribbon(name, samples, mat, sign=1):
    # samples: inner point, outer point. A thin curved strip, individually editable.
    v=[]; f=[]
    for a,b in samples:
        v.extend((a,b))
    for j in range(len(samples)-1):
        a=2*j; face=(a,a+2,a+3,a+1)
        f.append(face if sign>0 else tuple(reversed(face)))
    return mesh_object(name,v,f,mat)


def eye_lines(sign, side, liner, brow, crease):
    for upper in (True,False):
        samples=[]
        for i in range(65):
            u=i/64
            theta=(PI if upper else -PI)*(1-u)
            x,z=aperture(theta)
            width=(.004+.029*math.sin(PI*u)**.75+.015*u if upper
                   else .0007+.008*u+.003*math.sin(PI*u))
            delta=width if upper else -width
            ey=eye_front(x,z)-.012
            z2=z+delta
            ey2=eye_front(x,z2)
            y2=min(ey-.001,ey2-.012) if ey2 is not None else ey-.001
            samples.append(((sign*x,ey,z),(sign*x,y2,z2)))
        # Deliberate outer taper across the existing lid onto the temple plane.
        x,z=aperture(0)
        end=samples[-1]
        for i in range(1,11):
            u=i/10
            nx=x+(.049 if upper else .020)*u
            nz=z+(.045 if upper else .016)*u
            y=(1-u)*end[0][1]+u*(base_front(nx,nz)-.008)
            e=eye_front(nx,nz)
            if e is not None:
                y=min(y,e-.012)
            samples.append(((sign*nx,y,nz),(sign*nx,y-.001,nz+(end[1][2]-end[0][2])*(1-u))))
        ribbon(('Upper lash | ' if upper else 'Lower lash | ')+side,samples,liner,sign if upper else -sign)
    samples=[]
    for i in range(65):
        u=i/64; x=.153+.507*u
        z=1.274+.069*math.sin(PI*u*.86)-.011*u
        width=.040*math.sin(PI*(.016+.982*u))**.57*(1.18-.48*u)
        y=base_front(x,z)-.011
        z2=z+width
        samples.append(((sign*x,y,z),(sign*x,base_front(x,z2)-.012,z2)))
    ribbon('Brow | '+side,samples,brow,sign)
    samples=[]
    for i in range(56):
        u=.12+.75*i/55
        x,z=aperture(PI*(1-u)); z+=.072
        y=base_front(x,z)-.011
        e=eye_front(x,z)
        if e is not None: y=min(y,e-.018)
        w=.0065*math.sin(PI*i/55)**.8
        samples.append(((sign*x,y,z),(sign*x,y-.001,z+w)))
    ribbon('Lid fold | '+side,samples,crease,sign)


def lips(upper_mat, lower_mat, seam_mat, nostril_mat):
    def seam_z(u):
        return .448+.003*u*u-.003*math.cos(PI*u)
    def contour(u, upper):
        env=max(0,1-u*u)**.79
        if upper:
            return env*(.026+.020*bell(abs(u)-.29,.15))
        return -.048*env*(1-.10*abs(u))
    for upper,mat in ((True,upper_mat),(False,lower_mat)):
        verts=[]; faces=[]
        for i in range(65):
            t=-1+2*i/64
            for j in range(9):
                f=j/8
                z=seam_z(t)+f*contour(t,upper)
                x=.203*t
                y=base_front(x,z)-.0013-.014*(1-t*t)*math.sin(PI*f)
                verts.append((x,y,z))
        for i in range(64):
            for j in range(8):
                a=i*9+j
                face=(a,a+9,a+10,a+1)
                faces.append(face if upper else tuple(reversed(face)))
        mesh_object(('Upper' if upper else 'Lower')+' lip | neutral',verts,faces,mat)
    samples=[]
    for i in range(65):
        t=-1+2*i/64; x=.207*t; z=seam_z(t)
        w=.0027+.0037*(1-t*t)
        y=base_front(x,z)-.005
        samples.append(((x,y,z-w/2),(x,y-.0005,z+w/2)))
    ribbon('Mouth seam | rest',samples,seam_mat)
    for sign in [-1,1]:
        samples=[]
        for i in range(28):
            u=i/27; x=.072+.067*u
            z=.729+.004*u+.0045*math.sin(PI*u); w=.0056*math.sin(PI*u)
            samples.append(((sign*x,base_front(x,z)-.003,z),
                            (sign*x,base_front(x,z+w)-.003,z+w)))
        ribbon('Nostril | '+('L' if sign>0 else 'R'),samples,nostril_mat,sign)


def ears(skin, inner_skin):
    # Smooth radial shell facing laterally and slightly forward, with a genuine
    # concha depression and raised outer helix. The bulk intersects the cranium.
    for sign in [-1,1]:
        vertices=[]; faces=[]; mats=[]
        radial=((0,.010),(.18,.012),(.37,.023),(.51,.056),(.62,.039),
                (.73,.043),(.84,.090),(.91,.097),(1,.033),(.94,-.023))
        ns=64
        for r,dx in radial:
            for i in range(ns):
                t=TAU*i/ns; dy=.150*math.cos(t); dz=.238*math.sin(t)
                y=.028+dy*r+.22*dz*r
                x=(.754+dx+(.036*math.sin(t)+.024*math.cos(t))*r
                   -.055*(math.sin(t)*r)**2)
                vertices.append((sign*x,y,.949+dz*r))
        for j in range(len(radial)-1):
            for i in range(ns):
                a=j*ns+i;b=j*ns+(i+1)%ns
                faces.append((a,b,b+ns,a+ns))
                mats.append(1 if 1<=j<=2 else 0)
        obj=mesh_object('Ear | '+('L' if sign>0 else 'R'),vertices,faces,skin,True)
        obj.data.materials.append(inner_skin)
        for p,m in zip(obj.data.polygons,mats): p.material_index=m


def build_head():
    skin=material('Viya | rose ivory skin',SKIN_COLOR)
    upper=material('Viya | upper lip rose','c88686',.24)
    lower=material('Viya | lower lip rose','de9b98',.30)
    seam=material('Viya | lip line','905960',.16)
    lining=material('Viya | muted rose recess','b67d75',.16)
    earskin=material('Viya | inner ears','d8978d',.22)
    sclera=material('Viya | pearl sclera','f4e7e0',.19,.46)
    iris=material('Viya | umber amber iris','673940',.19,.53)
    colors=iris.node_tree.nodes.new('ShaderNodeVertexColor')
    colors.layer_name='Iris pigment'
    iris.node_tree.links.new(colors.outputs['Color'],iris.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    pupil=material('Viya | deep pupil','2b1826',.16,.43)
    gleam=material('Viya | living eye light','fff1e2',.08,.52)
    ink=material('Viya | plum kohl','39252d',.17)
    brow=material('Viya | umber brow','59403d',.15)
    crease=material('Viya | soft lid crease','cf938a',.13)
    cranium(skin)
    ears(skin,earskin)
    lips(upper,lower,seam,lining)
    for sign,side in [(-1,'R'),(1,'L')]:
        globe(sign,side,sclera)
        x,z=EYE_X-.003,EYE_Z+.025
        eye_disc('Iris | '+side,sign,x,z,.115,.124,iris,.0023,True)
        eye_disc('Pupil | '+side,sign,x,z,.049,.063,pupil,.0035)
        eye_disc('Iris highlight | '+side,sign,x-.038*sign,z+.013,.020,.012,gleam,.0050)
        eye_disc('Iris catchlight | '+side,sign,x+.040*sign,z-.047,.007,.006,gleam,.0050)
        eye_lines(sign,side,ink,brow,crease)
