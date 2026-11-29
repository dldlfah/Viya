"""Continue the saved face: local continuous mouth surface and source-sized eye caps."""
import array
import csv
import hashlib
import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'parameters.json').read_text())
PARENT=HERE.parent/'profile_refinement_v1'
spec=importlib.util.spec_from_file_location('profile_helpers',PARENT/'refine_profile.py')
R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
H=R.H;H.OUT=HERE/'review'
MODEL=HERE/'viya_surface_refinement.blend'
INPUT=PARENT/'viya_profile_refinement.blend'
HEAD=R.HEAD
VIEWS=R.VIEWS

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(name,data):(HERE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def key_fingerprint(o):
    return {k.name:{'coordinates':R.digest([c for v in k.data for c in v.co]),'value':k.value,'relative_key':k.relative_key.name} for k in o.data.shape_keys.key_blocks}

def neutral_y(x,z):
    w=max(1e-9,H.interp(z,1));f=max(0,1-(x/w)**2)
    return H.interp(z,4)-H.interp(z,2)*f**H.P['front_cross_section_power']

def mouth_curve_z(x):
    pts=H.MOUTH
    if x<=pts[0].x:return pts[0].y
    if x>=pts[-1].x:return pts[-1].y
    for a,b in zip(pts,pts[1:]):
        if a.x<=x<=b.x:return a.y+(b.y-a.y)*(x-a.x)/(b.x-a.x)
    raise AssertionError(x)

def mouth_surface(x,z):
    p=P['mouth_patch']
    center=R.pchip(p['base_center_y_by_z_m'],z)
    y=neutral_y(x,z)+(center-neutral_y(0,z))*H.gauss(x,p['base_depth_x_sigma_m'])
    nx,nz=p['nose_center_xz_m'];sx,sz=p['nose_sigma_xz_m']
    y-=p['nose_depth_m']*H.gauss(x-nx,sx)*H.gauss(z-nz,sz)
    sx,sz=p['bridge_sigma_xz_m']
    y-=p['bridge_depth_m']*H.gauss(x,sx)*H.gauss(z-p['bridge_center_z_m'],sz)
    dz=z-mouth_curve_z(x)
    ends=H.smooth(H.MOUTH[0].x,H.MOUTH[0].x+p['corner_fade_m'],x)*(1-H.smooth(H.MOUTH[-1].x-p['corner_fade_m'],H.MOUTH[-1].x,x))
    y+=ends*p['mouth_seam_depth_m']*H.gauss(dz,p['mouth_seam_sigma_z_m'])
    y-=ends*p['lower_lip_depth_m']*H.gauss(dz-p['lower_lip_offset_z_m'],p['lower_lip_sigma_z_m'])
    return y

def eye_regions():
    out=[]
    for e,loop in zip(H.REG['source_eyes'],H.EYES):
        cx=sum(v.x for v in loop)/len(loop);cz=sum(v.y for v in loop)/len(loop)
        out.append({'id':e['id'],'loop':loop,'center':(cx,cz),
            'upper':H.dense([H.registered(p) for p in e['upper']]),
            'lower':H.dense([H.registered(p) for p in e['lower']])})
    return out

def skin_eye_y(x,z,e):
    p=P['eyes'];cx,cz=e['center']
    old=R.warp((x,neutral_y(x,z),z))[1]
    cy=R.warp((cx,neutral_y(cx,z),z))[1]
    slope=math.copysign(p['tangent_slope_abs_dy_dx'],cx)
    plane=cy+slope*(x-cx)+.5*p['tangent_curvature_per_m']*(x-cx)**2
    base=old*(1-p['tangent_blend'])+plane*p['tangent_blend']
    return base

def build():
    assert sha(INPUT)==P['input_sha256'];bpy.ops.wm.open_mainfile(filepath=str(INPUT))
    before=R.persistent_fingerprint();head=bpy.data.objects[HEAD];original_keys=key_fingerprint(head)
    profile=head.data.shape_keys.key_blocks[R.P['shape_key']];assert profile.value==1
    front={l.vertex_index for i,l in enumerate(head.data.loops) if head.data.uv_layers['VIYA_whole_source_registration'].data[i].uv.length>0}
    # Same-XZ front rim pairs distinguish the skin rim from its recessed inner wall.
    coincident=defaultdict(list)
    for i in front:
        v=head.data.vertices[i].co;coincident[(round(v.x,7),round(v.z,7))].append(i)
    inner_rim=set();skin_rim=set();pairs=[]
    for ids in coincident.values():
        if len(ids)==2:
            ids.sort(key=lambda i:head.data.vertices[i].co.y)
            a,b=ids;gap=head.data.vertices[b].co.y-head.data.vertices[a].co.y
            if 0.0014<gap<0.0018:skin_rim.add(a);inner_rim.add(b);pairs.append((a,b))
    assert len(pairs)>50,len(pairs)
    k=head.shape_key_add(name=P['shape_key'],from_mix=True);k.relative_key=profile;k.value=1
    regions=eye_regions();changes=[];counts=defaultdict(int)
    for i in sorted(front):
        basis=head.data.vertices[i].co;current=profile.data[i].co.copy();x,z=basis.x,basis.z;y=current.y;role=[]
        p=P['mouth_patch'];weight=H.smooth(*p['fade_in_z_m'],z)*(1-H.smooth(*p['fade_out_z_m'],z))*(1-H.smooth(*p['fade_out_abs_x_m'],abs(x)))
        if weight>0:
            y=y*(1-weight)+mouth_surface(x,z)*weight;role.append('mouth_nose_skin')
        for e in regions:
            if abs(x-e['center'][0])>.035 or abs(z-e['center'][1])>.025:continue
            d=H.distance((x,z),e['loop'],True);inside=H.inside((x,z),e['loop'])
            if not inside and d>=P['eyes']['skin_outer_fade_m']:continue
            ocular=(inside and i not in skin_rim) or i in inner_rim
            base=skin_eye_y(x,z,e)
            if ocular:
                y=base+P['eyes']['inner_boundary_recess_m']-P['eyes']['cap_bulge_m']*(1-H.gauss(d,P['eyes']['cap_bulge_sigma_m']))
                role.append(e['id']+'_ocular_cap')
            else:
                rim=-P['eyes']['upper_rim_depth_m']*H.gauss(H.distance((x,z),e['upper']),P['eyes']['upper_rim_sigma_m'])
                rim-=P['eyes']['lower_rim_depth_m']*H.gauss(H.distance((x,z),e['lower']),P['eyes']['lower_rim_sigma_m'])
                weight=1-H.smooth(0,P['eyes']['skin_outer_fade_m'],d)
                y=y*(1-weight)+(base+rim)*weight;role.append(e['id']+'_skin_lid')
        k.data[i].co=(current.x,y,current.z)
        if abs(y-current.y)>1e-9:
            changes.append([i,'+'.join(role),*current,*k.data[i].co,abs(y-current.y)])
            for r in role:counts[r]+=1
    assert before==R.persistent_fingerprint()
    assert {name:key_fingerprint(head)[name] for name in original_keys}==original_keys
    assert all(abs(v.co.x-profile.data[i].co.x)==abs(v.co.z-profile.data[i].co.z)==0 for i,v in enumerate(k.data))
    gaps=[k.data[b].co.y-k.data[a].co.y for a,b in pairs];assert min(gaps)>0
    audit=R.evaluated_audit()
    assert all(a['boundary_edges']==a['nonmanifold_edges']==a['zero_area_faces']==a['nonfinite']==0 for a in audit.values())
    with (HERE/'changed_vertices.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['vertex','region','old_x_m','old_y_m','old_z_m','new_x_m','new_y_m','new_z_m','abs_depth_change_m']);w.writerows(changes)
    # Save selected patch second-difference diagnostics, not a visual quality score.
    d2={}
    for name,func in [('before',lambda x,z:R.warp((x,H.face_y(x,z),z))[1]),('after',mouth_surface)]:
        vals=[];step=.001
        for xi in range(-20,21):
            for zi in range(65,81):
                x,z=xi*.001,zi*.001;vals.append(abs(func(x,z+step)-2*func(x,z)+func(x,z-step)))
        vals.sort();d2[name]={'mean_abs_second_difference_m':sum(vals)/len(vals),'p95_abs_second_difference_m':vals[int(.95*len(vals))],'samples':len(vals),'z_step_m':step}
    for v in VIEWS:H.render(v,'color_'+v)
    clay=bpy.data.materials.get('Neutral_clay') or bpy.data.materials.new('Neutral_clay');clay.use_nodes=True
    bs=clay.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.55,.55,.55,1);bs.inputs['Roughness'].default_value=.8
    slots={o.name:list(o.data.materials) for o in bpy.context.scene.objects if o.type=='MESH'}
    for o in bpy.context.scene.objects:
        if o.type=='MESH':o.data.materials[0]=clay
    for v in VIEWS:H.render(v,'clay_'+v)
    for o in bpy.context.scene.objects:
        if o.type=='MESH':o.data.materials[0]=slots[o.name][0]
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(MODEL),compress=True)
    assert R.persistent_fingerprint()==before
    dump('build_result.json',{'input_sha256':sha(INPUT),'model_sha256':sha(MODEL),'persistent_fingerprint':before,'original_keys':original_keys,
        'evaluated_audit':audit,'new_key':key_fingerprint(head)[P['shape_key']],'new_key_relative_to':profile.name,
        'changed_vertices':len(changes),'region_counts':dict(counts),'max_depth_change_m':max(c[-1] for c in changes),
        'all_xz_unchanged':True,'rim_pairs':len(pairs),'minimum_inner_wall_gap_m':min(gaps),'mouth_patch_diagnostic':d2,
        'paid_submissions':0,'spent_credits':0,'full_face_visual_pass':False,'producer_acceptance':False,'game_integration':False})
    print('SURFACE_BUILT',sha(MODEL),len(changes),dict(counts),'maxdy',max(c[-1] for c in changes),'gap',min(gaps))

def verify():
    r=json.loads((HERE/'build_result.json').read_text());assert sha(INPUT)==r['input_sha256'];assert sha(MODEL)==r['model_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(MODEL));assert R.persistent_fingerprint()==r['persistent_fingerprint'];assert R.evaluated_audit()==r['evaluated_audit']
    o=bpy.data.objects[HEAD];keys=key_fingerprint(o);assert {n:keys[n] for n in r['original_keys']}==r['original_keys'];assert keys[P['shape_key']]==r['new_key']
    assert not bpy.data.libraries and not any(o.type=='ARMATURE' for o in bpy.context.scene.objects)
    H.render('three_quarter','color_three_quarter_reopened')
    dump('reopen_result.json',{'model_sha256':sha(MODEL),'basis_and_original_profile_key_equal':True,'new_key_and_evaluated_positions_equal':True,'source_uv_attributes_topology_transforms_equal':True,'external_blend_dependencies':0,'armatures':0,'face_visual_pass':False})
    print('SURFACE_REOPENED')

if __name__=='__main__':{'build':build,'verify':verify}[sys.argv[sys.argv.index('--')+1]]()
