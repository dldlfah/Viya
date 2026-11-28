"""Independent source-registered stylized face surface. No rejected geometry loaded."""
import array
import hashlib
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
P=json.loads((HERE/'parameters.json').read_text())
REG=json.loads((HERE/'source_registration.json').read_text())
OUT=HERE/'review'
MODEL=HERE/'viya_anime_face_rebuild.blend'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def smooth(a,b,x):
    t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
def gauss(x,s):return math.exp(-.5*(x/s)**2)


def interp(z,col):
    if col in [1,2,3] and z>=P.get('elliptic_crown_from_z_m',1):
        start=P['elliptic_crown_from_z_m'];top=P['elliptic_crown_top_z_m']
        row=next(r for r in P['outline_z_halfwidth_frontdepth_backdepth_centery'] if r[0]==start)
        return row[col]*math.sqrt(max(0,1-((z-start)/(top-start))**2))
    rows=P['outline_z_halfwidth_frontdepth_backdepth_centery']
    xs=[r[0] for r in rows];ys=[r[col] for r in rows]
    if z<=xs[0]:return ys[0]
    if z>=xs[-1]:return ys[-1]
    hs=[b-a for a,b in zip(xs,xs[1:])];ds=[(b-a)/h for a,b,h in zip(ys,ys[1:],hs)]
    ms=[ds[0]]+[0]*(len(xs)-2)+[ds[-1]]
    for i in range(1,len(xs)-1):
        if ds[i-1]*ds[i]>0:
            a=2*hs[i]+hs[i-1];b=hs[i]+2*hs[i-1]
            ms[i]=(a+b)/(a/ds[i-1]+b/ds[i])
    i=next(j for j in range(len(xs)-1) if xs[j]<=z<=xs[j+1]);t=(z-xs[i])/hs[i]
    return (2*t**3-3*t*t+1)*ys[i]+(t**3-2*t*t+t)*hs[i]*ms[i]+(-2*t**3+3*t*t)*ys[i+1]+(t**3-t*t)*hs[i]*ms[i+1]


ANGLE=math.radians(P['coordinate_registration']['eye_axis_neutralization_deg'])
C,S=math.cos(ANGLE),math.sin(ANGLE)
SCALE=P['coordinate_registration']['meters_per_source_px']
CX,CY=P['coordinate_registration']['source_center_px']
EZ=P['coordinate_registration']['eye_axis_z_m']


def registered(px):
    x,y=px[0]-CX,px[1]-CY
    return Vector(((C*x-S*y)*SCALE,EZ-(S*x+C*y)*SCALE))


def source_px(x,z):
    a,b=x/SCALE,(EZ-z)/SCALE
    return (CX+C*a+S*b,CY-S*a+C*b)


def inside(p,poly):
    x,y=p;hit=False
    for a,b in zip(poly,poly[1:]+poly[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:hit=not hit
    return hit


def distance(p,poly,closed=False):
    result=1e9;p=Vector(p)
    for a,b in zip(poly,poly[1:]+([poly[0]] if closed else [])):
        a,b=Vector(a),Vector(b);d=b-a
        t=max(0,min(1,(p-a).dot(d)/max(d.length_squared,1e-20)))
        result=min(result,(p-a-t*d).length)
    return result


def dense(points,n=4):
    out=[]
    for a,b in zip(points,points[1:]):
        a,b=Vector(a),Vector(b)
        out.extend([a.lerp(b,j/n) for j in range(n)])
    return out+[Vector(points[-1])]


EYES=[]
for e in REG['source_eyes']:
    # Exact observed upper/lower paths share one whole-face coordinate transform.
    upper=dense([registered(p) for p in e['upper']])
    lower=dense([registered(p) for p in e['lower']])
    loop=upper+list(reversed(lower))
    clean=[]
    for p in loop:
        if not clean or (p-clean[-1]).length>1e-7:clean.append(p)
    if (clean[0]-clean[-1]).length<1e-7:clean.pop()
    EYES.append(clean)
MOUTH=dense([registered(p) for p in REG['source_mouth']])
NOSE=registered(P['nose']['source_tip_px'])


def face_y(x,z,front=True,boundary=False):
    w=max(1e-9,interp(z,1));cy=interp(z,4)
    if boundary:return cy
    f=max(0,1-(x/w)**2)
    if not front:return cy+interp(z,3)*f**.5
    y=cy-interp(z,2)*f**P['front_cross_section_power']
    n=P['nose'];y-=f**2*n['tip_depth_m']*gauss(x-NOSE.x,n['tip_sigma_x_m'])*gauss(z-NOSE.y,n['tip_sigma_z_m'])
    y-=f**2*n['bridge_depth_m']*gauss(x,.006)*gauss(z-(NOSE.y+.012),.012)
    for loop in EYES:
        d=distance((x,z),loop,True)
        if inside((x,z),loop):y-=P['eye_surface']['bulge_m']*(1-gauss(d,.0016))
        y-=P['eye_surface']['rim_depth_m']*gauss(d,P['eye_surface']['rim_sigma_m'])
    d=distance((x,z),MOUTH)
    y+=P['mouth']['seam_recess_m']*gauss(d,.00065)
    y-=P['mouth']['lip_ridge_m']*gauss(d-.0016,.0010)
    return y


def mask_at(x,z):
    px=source_px(x,z);poly=REG['visible_face_mask_px'];d=distance(px,poly,True)
    value=smooth(0,5,d) if inside(px,poly) else 0
    for loop in EYES:
        d=distance((x,z),loop,True)
        value=max(value,1 if inside((x,z),loop) else 1-smooth(.0005,.0020,d))
    for brow in REG['source_brows']:
        d=distance(px,brow)
        value=max(value,1-smooth(1.2,3.0,d))
    for crease in REG['source_upper_creases']:
        value=max(value,1-smooth(1.2,3.0,distance(px,crease)))
    return value


def make_material():
    img=bpy.data.images.load(str(ROOT/REG['source_front']),check_existing=False);img.pack()
    m=bpy.data.materials.new('VIYA_source_registered_color_UNAPPROVED');m.use_nodes=True
    ns=m.node_tree.nodes;ns.clear();out=ns.new('ShaderNodeOutputMaterial');mixshader=ns.new('ShaderNodeMixShader');mixshader.inputs[0].default_value=.65
    bs=ns.new('ShaderNodeBsdfPrincipled');bs.inputs['Roughness'].default_value=.8;bs.inputs['Specular IOR Level'].default_value=.08
    emission=ns.new('ShaderNodeEmission');texture=ns.new('ShaderNodeTexImage');texture.image=img;texture.interpolation='Linear'
    uv=ns.new('ShaderNodeUVMap');uv.uv_map='VIYA_whole_source_registration'
    attr=ns.new('ShaderNodeVertexColor');attr.layer_name='SourceBlend'
    maskimg=bpy.data.images.load(str(HERE/'source_skin_mask.png'),check_existing=False);maskimg.colorspace_settings.name='Non-Color';maskimg.pack()
    mask=ns.new('ShaderNodeTexImage');mask.image=maskimg;mask.interpolation='Linear'
    multiply=ns.new('ShaderNodeMath');multiply.operation='MULTIPLY'
    mix=ns.new('ShaderNodeMixRGB');mix.blend_type='MIX'
    # Working underpaint, not a recovery of hidden source skin.
    record=json.loads((HERE/'source_mask_record.json').read_text());mix.inputs[1].default_value=(*record['underpaint_linear_rgb'],1)
    ls=m.node_tree.links;ls.new(uv.outputs['UV'],texture.inputs['Vector']);ls.new(uv.outputs['UV'],mask.inputs['Vector']);ls.new(attr.outputs['Alpha'],multiply.inputs[0]);ls.new(mask.outputs['Color'],multiply.inputs[1]);ls.new(multiply.outputs[0],mix.inputs[0]);ls.new(texture.outputs['Color'],mix.inputs[2])
    ls.new(mix.outputs[0],bs.inputs['Base Color']);ls.new(mix.outputs[0],emission.inputs['Color']);ls.new(bs.outputs[0],mixshader.inputs[1]);ls.new(emission.outputs[0],mixshader.inputs[2]);ls.new(mixshader.outputs[0],out.inputs[0])
    return m


def make_head(mat):
    points=[];edges=[];outer=[]
    # Independent head boundary, including an authored covered skull.
    zs=[.027+i*(.230-.027)/100 for i in range(101)]
    outline=[Vector((-interp(z,1),z)) for z in zs]+[Vector((interp(z,1),z)) for z in reversed(zs[1:-1])]
    for p in outline:outer.append(len(points));points.append(p)
    edges.extend((outer[i],outer[(i+1)%len(outer)]) for i in range(len(outer)))
    # Uniform XZ sampling stretches grazing-side triangles in3D. Sample by angle too.
    for side in [-1,1]:
        for angle in P.get('side_support_angles_degrees',[]):
            ids=[]
            for z in zs[1:-1]:
                ids.append(len(points));points.append(Vector((side*interp(z,1)*math.sin(math.radians(angle)),z)))
            edges.extend(zip(ids,ids[1:]))
    for loop in EYES:
        for factor in [.84,1.,1.18,1.40]:
            center=sum(loop,Vector((0,0)))/len(loop);ids=[]
            for p in loop:ids.append(len(points));points.append(center+(p-center)*factor)
            edges.extend((ids[i],ids[(i+1)%len(ids)]) for i in range(len(ids)))
    for offset in [-.003,-.0015,0,.0015,.003]:
        ids=[]
        for p in MOUTH:ids.append(len(points));points.append(p+Vector((0,offset)))
        edges.extend(zip(ids,ids[1:]))
    def grid(xa,xb,za,zb,step):
        for i in range(round((xb-xa)/step)+1):
            for j in range(round((zb-za)/step)+1):
                p=Vector((xa+i*step,za+j*step))
                if inside(p,outline) and distance(p,outline,True)>.0008:points.append(p)
    grid(-.08,.08,.029,.229,P['grid_step_m'])
    grid(-.069,.069,.083,.141,P['detail_step_m'])
    grid(-.030,.030,.053,.108,P['detail_step_m'])
    vs,es,fs,orig,_,_=delaunay_2d_cdt(points,edges,[],0,1e-7,True)
    outer_set=set(outer);bounds={i for i,ids in enumerate(orig) if any(k in outer_set for k in ids)}
    faces=[list(f) for f in fs if inside(sum((vs[i] for i in f),Vector((0,0)))/len(f),outline)]
    groups=[]
    for f in faces:
        p=sum((vs[i] for i in f),Vector((0,0)))/len(f)
        groups.append(next((j+1 for j,e in enumerate(EYES) if inside(p,e)),0))
    incidence={}
    for f,g in zip(faces,groups):
        for a,b in zip(f,f[1:]+f[:1]):incidence.setdefault(tuple(sorted((a,b))),[]).append(g)
    rims=[edge for edge,gs in incidence.items() if len(gs)==2 and (gs[0]==0)!=(gs[1]==0)]
    rim_vertices={i for e in rims for i in e}
    used=sorted({i for f in faces for i in f});front={};back={};verts=[];colors=[];source_uv=[]
    for i in used:
        p=vs[i];front[i]=len(verts);verts.append((p.x,face_y(p.x,p.y,boundary=i in bounds),p.y));colors.append(mask_at(p.x,p.y));px=source_px(p.x,p.y);source_uv.append((px[0]/1536,1-px[1]/2048))
    for i in used:
        if i in bounds:back[i]=front[i];continue
        p=vs[i];back[i]=len(verts);verts.append((p.x,face_y(p.x,p.y,front=False),p.y));colors.append(0);source_uv.append((0,0))
    ocular={};eye_vertices={i for f,g in zip(faces,groups) if g for i in f}
    for i in eye_vertices:
        p=vs[i];d=min(distance(p,e,True) for e in EYES);inner=P['eye_surface']['inner_boundary_recess_m']*gauss(d,.0017)-P['eye_surface']['inner_bulge_m']*(1-gauss(d,.002))
        y=face_y(p.x,p.y)+inner
        if i in rim_vertices:
            ocular[i]=len(verts);verts.append((p.x,y,p.y));colors.append(mask_at(p.x,p.y));source_uv.append(source_uv[front[i]])
        else:
            ocular[i]=front[i];verts[front[i]]=(p.x,y,p.y)
    polys=[]
    for f,g in zip(faces,groups):polys.append([(ocular[i] if g else front[i]) for i in f])
    polys.extend([[back[i] for i in reversed(f)] for f in faces])
    polys.extend([[front[a],front[b],ocular[b],ocular[a]] for a,b in rims])
    mesh=bpy.data.meshes.new('VIYA_source_face_new_surface');mesh.from_pydata(verts,[],polys);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(mesh);bm.free()
    o=bpy.data.objects.new('VIYA_anime_head_REBUILD_UNAPPROVED',mesh);bpy.context.scene.collection.objects.link(o);mesh.materials.append(mat)
    mesh.uv_layers.new(name='VIYA_whole_source_registration');mesh.color_attributes.new(name='SourceBlend',type='FLOAT_COLOR',domain='CORNER')
    uvs=[];rgba=[]
    for poly in mesh.polygons:
        poly.use_smooth=True
        for li in poly.loop_indices:
            vi=mesh.loops[li].vertex_index;uvs.extend(source_uv[vi]);rgba.extend((1,1,1,colors[vi]))
    # Custom-data allocation invalidates earlier RNA references. Reacquire by name.
    mesh.uv_layers['VIYA_whole_source_registration'].data.foreach_set('uv',uvs)
    mesh.color_attributes['SourceBlend'].data.foreach_set('color',rgba)
    for li,l in enumerate(mesh.loops):
        assert max(abs(mesh.uv_layers['VIYA_whole_source_registration'].data[li].uv[j]-source_uv[l.vertex_index][j]) for j in [0,1])<1e-6
        assert abs(mesh.color_attributes['SourceBlend'].data[li].color[3]-colors[l.vertex_index])<1e-6
    # Geometry is the authored base, not a deformation of previous CC0 or Meshy heads.
    o['scope']='Connected skin rim/recessed eye wall/curved ocular surface; no separate sphere eye helpers, no rig/animation acceptance.'
    return o


def setup():
    s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=32;s.cycles.seed=13;s.cycles.use_denoising=False
    s.render.resolution_x=512;s.render.resolution_y=640;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=True;s.view_settings.view_transform='Standard'
    s.world=bpy.data.worlds.new('FaceRebuild_World');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.15
    for name,pos,power,size in [('Key',(.4,-.6,.6),5,.5),('Fill',(-.5,-.3,.35),2,.5),('Rim',(.2,.5,.4),3,.4)]:
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.size=size;o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.11))-o.location).to_track_quat('-Z','Y').to_euler()
    c=bpy.data.cameras.new('SameFixedHeadCamera');c.type='ORTHO';c.ortho_scale=.335;s.camera=bpy.data.objects.new('SameFixedHeadCamera',c);s.collection.objects.link(s.camera)


def context_forms(mat):
    """Provisional neck/ear forms; not source-measured anatomy or joined/rigged parts."""
    for side in [-1,1]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=(side*.076,.002,.112))
        o=bpy.context.object;o.name=('L' if side<0 else 'R')+'_ear_context_UNAPPROVED';o.scale=(.006,.009,.017);o.data.materials.append(mat)
        for f in o.data.polygons:f.use_smooth=True
    bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.026,radius2=.023,depth=.09,location=(0,.014,.025))
    o=bpy.context.object;o.name='Neck_context_UNAPPROVED';o.data.materials.append(mat)
    for f in o.data.polygons:f.use_smooth=True


def context_lighting(mat):
    ns=mat.node_tree.nodes;bs=ns.get('Principled BSDF');out=ns.get('Material Output')
    emission=ns.get('VIYA_ContextEmission') or ns.get('Emission') or ns.new('ShaderNodeEmission');emission.name='VIYA_ContextEmission';emission.inputs['Color'].default_value=bs.inputs['Base Color'].default_value
    mix=ns.get('VIYA_ContextMix') or ns.get('Mix Shader') or ns.new('ShaderNodeMixShader');mix.name='VIYA_ContextMix';mix.inputs[0].default_value=.65
    mat.node_tree.links.new(bs.outputs[0],mix.inputs[1]);mat.node_tree.links.new(emission.outputs[0],mix.inputs[2]);mat.node_tree.links.new(mix.outputs[0],out.inputs[0])


def render(view,tag):
    s=bpy.context.scene;target=Vector((0,0,.104));poses={'front':(0,-1,.104),'three_quarter':(.72,-1,.104),'three_quarter_opposite':(-.72,-1,.104),'screen_right_profile':(-1,0,.104),'screen_left_profile':(1,0,.104),'game_high_angle':(0,-math.cos(math.radians(55)),.104+math.sin(math.radians(55)))}
    s.camera.location=poses[view];s.camera.rotation_euler=(target-s.camera.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(OUT/(tag+'.png'));bpy.ops.render.render(write_still=True)


def snapshot():
    result={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH':continue
        m=o.data;bm=bmesh.new();bm.from_mesh(m)
        result[o.name]={'vertices':len(m.vertices),'faces':len(m.polygons),'positions_sha256':hashlib.sha256(array.array('f',[v for p in m.vertices for v in p.co]).tobytes()).hexdigest(),'topology_sha256':hashlib.sha256(array.array('I',[i for p in m.polygons for i in p.vertices]).tobytes()).hexdigest(),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'degenerate_faces':sum(f.calc_area()<1e-12 for f in bm.faces),'nonfinite':sum(not math.isfinite(c) for v in m.vertices for c in v.co)};bm.free()
    return result


def build():
    assert sha(ROOT/REG['source_front'])==REG['source_sha256'];bpy.ops.wm.read_factory_settings(use_empty=True);OUT.mkdir(exist_ok=True)
    mat=make_material();o=make_head(mat);setup()
    under=bpy.data.materials.new('Source_palette_underpaint_context');under.use_nodes=True;bs=under.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*json.loads((HERE/'source_mask_record.json').read_text())['underpaint_linear_rgb'],1);bs.inputs['Roughness'].default_value=.8
    context_lighting(under);context_forms(under);audit=snapshot();(HERE/'geometry_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    assert all(r['boundary_edges']==r['nonmanifold_edges']==r['degenerate_faces']==r['nonfinite']==0 for r in audit.values()),audit
    views=['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']
    for v in views:render(v,'color_'+v)
    clay=bpy.data.materials.new('Neutral_clay');clay.use_nodes=True;bs=clay.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.55,.55,.55,1);bs.inputs['Roughness'].default_value=.8;o.data.materials[0]=clay
    materials={x.name:list(x.data.materials) for x in bpy.context.scene.objects if x.type=='MESH'}
    for x in bpy.context.scene.objects:
        if x.type=='MESH':x.data.materials[0]=clay
    for v in views:render(v,'clay_'+v)
    for x in bpy.context.scene.objects:
        if x.type=='MESH':x.data.materials[0]=mat if x==o else materials[x.name][0]
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(MODEL),compress=True)
    r={'model_sha256':sha(MODEL),'source_sha256':REG['source_sha256'],'independent_new_geometry':True,'prior_rejected_models_loaded':0,'snapshot':audit,'materials':list(o.data.materials.keys()),'packed_original_image_sha256':sha(ROOT/REG['source_front']),'paid_submissions':0,'spent_credits':0,'game_integration':False,'face_accepted':False,'scope':'Shape/color reconstruction study with provisional ear/neck context. No body/rig/animation, full contact or source-likeness approval.'}
    (HERE/'build_result.json').write_text(json.dumps(r,indent=2)+'\n');print('FACE_REBUILD_BUILT',json.dumps(audit))


def verify():
    r=json.loads((HERE/'build_result.json').read_text());assert sha(MODEL)==r['model_sha256'];bpy.ops.wm.open_mainfile(filepath=str(MODEL));assert snapshot()==r['snapshot']
    assert not bpy.data.libraries and not any(o.type=='ARMATURE' for o in bpy.context.scene.objects)
    imgs=[i for i in bpy.data.images if i.source=='FILE' and i.users];assert len(imgs)==2 and all(i.packed_file for i in imgs)
    assert sorted(hashlib.sha256(i.packed_file.data).hexdigest() for i in imgs)==sorted([r['source_sha256'],sha(HERE/'source_skin_mask.png')])
    head=bpy.data.objects['VIYA_anime_head_REBUILD_UNAPPROVED'];mesh=head.data;max_uv=0;max_alpha=0;expected={}
    for li,l in enumerate(mesh.loops):
        if l.vertex_index not in expected:
            p=mesh.vertices[l.vertex_index].co;front=p.y<=interp(p.z,4)+1e-7
            px=source_px(p.x,p.z);expected[l.vertex_index]=((px[0]/1536,1-px[1]/2048) if front else (0,0),mask_at(p.x,p.z) if front else 0)
        uv,alpha=expected[l.vertex_index]
        max_uv=max(max_uv,max(abs(mesh.uv_layers['VIYA_whole_source_registration'].data[li].uv[j]-uv[j]) for j in [0,1]))
        max_alpha=max(max_alpha,abs(mesh.color_attributes['SourceBlend'].data[li].color[3]-alpha))
    assert max_uv<1e-6 and max_alpha<1e-6,(max_uv,max_alpha)
    transforms={x.name:{'location':list(x.location),'scale':list(x.scale)} for x in bpy.context.scene.objects if x.type=='MESH'}
    for side in [-1,1]:
        ob=bpy.data.objects[('L' if side<0 else 'R')+'_ear_context_UNAPPROVED']
        assert max(abs(ob.location[j]-[side*.076,.002,.112][j]) for j in range(3))<1e-6
        assert max(abs(ob.scale[j]-[.006,.009,.017][j]) for j in range(3))<1e-6
    assert tuple(head.location)==(0,0,0) and tuple(head.scale)==(1,1,1)
    render('three_quarter','color_three_quarter_reopened')
    (HERE/'reopen_result.json').write_text(json.dumps({'model_sha256':sha(MODEL),'geometry_topology_equal':True,'packed_original_image_and_mask_equal':True,'maximum_reopened_analytical_uv_error':max_uv,'maximum_reopened_alpha_error':max_alpha,'object_transforms':transforms,'no_external_blend_dependencies':True,'armatures':0,'scope':'File/mesh persistence only; visual judgement remains separate.'},indent=2)+'\n');print('FACE_REBUILD_REOPENED')


def refresh_mask():
    """Same finalized geometry, corrected source segmentation and color context."""
    r=json.loads((HERE/'build_result.json').read_text());assert sha(MODEL)==r['model_sha256'];bpy.ops.wm.open_mainfile(filepath=str(MODEL));assert snapshot()==r['snapshot']
    mask=next(i for i in bpy.data.images if i.name.startswith('source_skin_mask'))
    mask.filepath=str(HERE/'source_skin_mask.png');mask.reload();mask.pack()
    head=bpy.data.objects['VIYA_anime_head_REBUILD_UNAPPROVED'];mesh=head.data;values=[]
    for l in mesh.loops:
        p=mesh.vertices[l.vertex_index].co;alpha=mask_at(p.x,p.z) if p.y<=interp(p.z,4)+1e-7 else 0;values.extend((1,1,1,alpha))
    mesh.color_attributes['SourceBlend'].data.foreach_set('color',values)
    # Original photographic source bytes remain unchanged; only context lighting is matched.
    context_lighting(bpy.data.materials['Source_palette_underpaint_context'])
    for v in ['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']:render(v,'color_'+v)
    assert snapshot()==r['snapshot'];bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(MODEL),compress=True)
    r['model_sha256']=sha(MODEL);r['source_mask_sha256']=sha(HERE/'source_skin_mask.png');r['source_registration_sha256']=sha(HERE/'source_registration.json');r['scope']='New connected head/eye surface with provisional ear/neck context. No body/rig/animation or source-likeness approval.'
    (HERE/'build_result.json').write_text(json.dumps(r,indent=2)+'\n');print('SOURCE_MASK_REFRESHED')


if __name__=='__main__':{'build':build,'verify':verify,'refresh_mask':refresh_mask}[sys.argv[sys.argv.index('--')+1]]()
