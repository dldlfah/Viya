"""Continue the saved connected face. Reversible whole-head profile cage, no rebuilt mesh."""
import array
import csv
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
P=json.loads((HERE/'parameters.json').read_text())
BASE=HERE.parent/'anime_face_rebuild_v1'
spec=importlib.util.spec_from_file_location('face_helpers',BASE/'build_face.py')
H=importlib.util.module_from_spec(spec);spec.loader.exec_module(H)
H.OUT=HERE/'review'
INPUT=(HERE/P['input_model']).resolve()
MODEL=HERE/'viya_profile_refinement.blend'
HEAD='VIYA_anime_head_REBUILD_UNAPPROVED'
VIEWS=['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(values,kind='f'):return hashlib.sha256(array.array(kind,values).tobytes()).hexdigest()
def write(name,data):(HERE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

def pchip(rows,x):
    xs=[p[0] for p in rows];ys=[p[1] for p in rows]
    if x<=xs[0]:return ys[0]
    if x>=xs[-1]:return ys[-1]
    hs=[b-a for a,b in zip(xs,xs[1:])];ds=[(b-a)/h for a,b,h in zip(ys,ys[1:],hs)]
    slopes=[ds[0]]+[0]*(len(rows)-2)+[ds[-1]]
    for i in range(1,len(rows)-1):
        if ds[i-1]*ds[i]>0:
            a=2*hs[i]+hs[i-1];b=hs[i]+2*hs[i-1]
            slopes[i]=(a+b)/(a/ds[i-1]+b/ds[i])
    i=next(i for i in range(len(rows)-1) if xs[i]<=x<=xs[i+1]);t=(x-xs[i])/hs[i]
    return (2*t**3-3*t*t+1)*ys[i]+(t**3-2*t*t+t)*hs[i]*slopes[i]+(-2*t**3+3*t*t)*ys[i+1]+(t**3-t*t)*hs[i]*slopes[i+1]

TARGET=P['target_front_center_y_by_original_z_m']+[[z,H.face_y(0,z)] for z in P['unchanged_upper_profile_knots_z_m']]
def warp(v):
    x,y,z=v
    wx=1-P['lower_jaw_width_reduction']*(1-H.smooth(*P['jaw_width_fade_z_m'],z))
    lift=P['chin_lift_m']*(1-H.smooth(*P['chin_lift_fade_z_m'],z))
    delta=pchip(TARGET,z)-H.face_y(0,z) if z<.145 else 0
    # One continuous cage, with front-face/local nose support rather than an
    # entire Z ring shear. The rejected unbounded shear made a transverse ridge.
    sigma=pchip(P['depth_falloff_sigma_x_by_z_m'],z)
    side_weight=math.exp(-.5*(x/sigma)**2)
    depth=max(H.interp(z,2),.001)
    facing=H.smooth(-.05,.65,(H.interp(z,4)-y)/depth)
    front_weight=1-(1-facing)*H.smooth(*P['front_weight_blend_z_m'],z)
    return (x*wx,y+delta*side_weight*front_weight,z+lift)

def persistent_fingerprint():
    out={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH':continue
        m=o.data
        out[o.name]={
            'basis_coordinates':digest([c for v in m.vertices for c in v.co]),
            'topology':digest([i for p in m.polygons for i in p.vertices],'I'),
            'uv_layers':{u.name:digest([c for p in u.data for c in p.uv]) for u in m.uv_layers},
            'color_attributes':{a.name:digest([c for p in a.data for c in p.color]) for a in m.color_attributes},
            'material_slots':list(m.materials.keys()),
            'location':list(o.location),'rotation':list(o.rotation_euler),'scale':list(o.scale),
            'modifiers':[(a.name,a.type) for a in o.modifiers]
        }
    return {'objects':out,'images':{i.name:hashlib.sha256(i.packed_file.data).hexdigest() for i in bpy.data.images if i.users and i.source=='FILE' and i.packed_file}}

def evaluated_audit():
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();out={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH':continue
        ob=o.evaluated_get(dg);m=ob.to_mesh();bm=bmesh.new();bm.from_mesh(m)
        out[o.name]={'vertices':len(m.vertices),'faces':len(m.polygons),
            'evaluated_coordinates':digest([c for v in m.vertices for c in v.co]),
            'topology':digest([i for p in m.polygons for i in p.vertices],'I'),
            'boundary_edges':sum(e.is_boundary for e in bm.edges),
            'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
            'zero_area_faces':sum(f.calc_area()<1e-12 for f in bm.faces),
            'nonfinite':sum(not math.isfinite(c) for v in m.vertices for c in v.co)}
        bm.free();ob.to_mesh_clear()
    return out

def build():
    assert sha(INPUT)==P['input_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(INPUT));before=persistent_fingerprint();old_audit=evaluated_audit()
    o=bpy.data.objects[HEAD];assert o.data.shape_keys is None
    o.shape_key_add(name='Basis');key=o.shape_key_add(name=P['shape_key']);key.value=1
    for src,dst in zip(o.data.vertices,key.data):dst.co=warp(src.co)
    key.slider_min=0;key.slider_max=1
    assert before==persistent_fingerprint()
    displacement=[(v.co-w.co).length for v,w in zip(o.data.vertices,key.data)]
    with (HERE/'vertex_displacements.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['vertex','basis_x_m','basis_y_m','basis_z_m','new_x_m','new_y_m','new_z_m','distance_m'])
        for a,b in zip(o.data.vertices,key.data):w.writerow([a.index,*a.co,*b.co,(a.co-b.co).length])
    with (HERE/'profile_curve.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['original_z_m','before_center_front_y_m','authored_target_y_m','new_z_m','x_scale'])
        for j in range(204):
            z=.027+j*.001;a=H.face_y(0,z);v=warp((1,a,z));w.writerow([z,a,v[1],v[2],v[0]])
    # Coordinates of art-bearing eye/mouth vertices retain frontal layout exactly.
    upper=[i for i,v in enumerate(o.data.vertices) if v.co.z>=.065]
    max_front=max(max(abs(o.data.vertices[i].co[k]-key.data[i].co[k]) for k in [0,2]) for i in upper)
    assert max_front==0
    audit=evaluated_audit()
    assert all(r['boundary_edges']==r['nonmanifold_edges']==r['zero_area_faces']==r['nonfinite']==0 for r in audit.values())
    for name in before['objects']:
        if name!=HEAD:assert audit[name]==old_audit[name]
    jac=[]
    for j in range(1001):
        z=.027+(.23-.027)*j/1000;eps=1e-7
        dz=(warp((0,0,z+eps))[2]-warp((0,0,z-eps))[2])/(2*eps)
        for y in [-.09,-.07,-.05,-.03,0,.03,.08]:
            dy=(warp((0,y+eps,z))[1]-warp((0,y-eps,z))[1])/(2*eps)
            jac.append(warp((1,0,z))[0]*dy*dz)
    assert min(jac)>0
    (HERE/'review').mkdir(exist_ok=True)
    key.value=0;H.render('front','basis_front_reproduced');key.value=1
    for v in VIEWS:H.render(v,'color_'+v)
    clay=bpy.data.materials.get('Neutral_clay') or bpy.data.materials.new('Neutral_clay');clay.use_nodes=True
    bs=clay.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.55,.55,.55,1);bs.inputs['Roughness'].default_value=.8
    slots={x.name:list(x.data.materials) for x in bpy.context.scene.objects if x.type=='MESH'}
    for x in bpy.context.scene.objects:
        if x.type=='MESH':x.data.materials[0]=clay
    for v in VIEWS:H.render(v,'clay_'+v)
    for x in bpy.context.scene.objects:
        if x.type=='MESH':x.data.materials[0]=slots[x.name][0]
    assert before==persistent_fingerprint();assert audit==evaluated_audit()
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(MODEL),compress=True)
    result={'input_model_sha256':sha(INPUT),'model_sha256':sha(MODEL),'persistent_fingerprint':before,'evaluated_audit':audit,
        'maximum_displacement_m':max(displacement),'unchanged_front_xz_above_z_m':.065,'maximum_upper_front_xz_change_m':max_front,
        'minimum_sampled_cage_jacobian':min(jac),'topology_uv_images_and_color_attributes_unchanged':True,
        'shape_key':P['shape_key'],'shape_key_default':key.value,'paid_submissions':0,'spent_credits':0,
        'full_face_visual_pass':False,'producer_acceptance':False,'game_integration':False,
        'limitations':'Uncalibrated source profiles differ. Provisional separate ears/neck. No independent eyeballs, eyelid/face rig, hair/body/weapon or GLB. Mesh checks are not a self-intersection or art approval.'}
    write('build_result.json',result);print('PROFILE_BUILT',result['model_sha256'],max(displacement))

def verify():
    r=json.loads((HERE/'build_result.json').read_text());assert sha(INPUT)==r['input_model_sha256'];assert sha(MODEL)==r['model_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(MODEL));assert persistent_fingerprint()==r['persistent_fingerprint'];assert evaluated_audit()==r['evaluated_audit']
    o=bpy.data.objects[HEAD];ks=o.data.shape_keys.key_blocks;assert list(ks.keys())==['Basis',P['shape_key']];assert ks[1].value==1
    assert all((v.co-w.co).length==0 for v,w in zip(o.data.vertices,ks[0].data))
    assert not bpy.data.libraries and not any(o.type=='ARMATURE' for o in bpy.context.scene.objects)
    H.render('three_quarter','color_three_quarter_reopened')
    write('reopen_result.json',{'model_sha256':sha(MODEL),'basis_source_uv_color_topology_and_material_slots_equal':True,
        'active_shape_evaluated_coordinates_equal':True,'shape_key_default':ks[1].value,'no_external_blend_dependencies':True,
        'armatures':0,'visual_acceptance':False});print('PROFILE_REOPENED')

if __name__=='__main__':{'build':build,'verify':verify}[sys.argv[sys.argv.index('--')+1]]()
