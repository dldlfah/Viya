"""Geometry-first anime proportion study, with the same old materials/cameras."""
import copy
import csv
import importlib.util
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
INPUT=HERE.parent/'lip_chin_refinement_v1/viya_lip_chin_refinement.blend'
OUTPUT=HERE/'viya_anime_proportion.blend'
OUT=HERE/'review'
PARAM=json.loads((HERE/'parameters.json').read_text());KEYS=PARAM['new_keys']
spec=importlib.util.spec_from_file_location('previous_lip_chin',HERE.parent/'lip_chin_refinement_v1/refine_lip_chin.py')
previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
shape=previous.shape;sha=previous.sha
shape.prior.prior.prior.REVIEW=OUT
shape.prior.prior.prior.prior.previous.original.utils.OUT=OUT


def clean(s):
    s=copy.deepcopy(s)
    for o in s.values():
        for k in KEYS:o['keys'].pop(k,None)
        o.pop('evaluated_control_positions',None)
    return s


def smooth(a,b,x):
    t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)


def gauss(x,s):return math.exp(-.5*(x/s)**2)


def switches(values):
    for o in shape.meshes():
        for name,value in zip(KEYS,values):
            if name in o.data.shape_keys.key_blocks:o.data.shape_keys.key_blocks[name].value=value


def monotone_map(x,knots,targets):
    """Fritsch-Carlson monotone cubic; no oscillating coordinate folds."""
    n=len(knots);h=[knots[i+1]-knots[i] for i in range(n-1)]
    d=[(targets[i+1]-targets[i])/h[i] for i in range(n-1)]
    m=[d[0]]+[0]*(n-2)+[d[-1]]
    for i in range(1,n-1):
        if d[i-1]*d[i]>0:
            w1=2*h[i]+h[i-1];w2=h[i]+2*h[i-1]
            m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])
    if x<=knots[0]:return targets[0]+m[0]*(x-knots[0])
    if x>=knots[-1]:return targets[-1]+m[-1]*(x-knots[-1])
    i=next(i for i in range(n-1) if knots[i]<=x<=knots[i+1]);t=(x-knots[i])/h[i]
    return (2*t**3-3*t*t+1)*targets[i]+(t**3-2*t*t+t)*h[i]*m[i]+(-2*t**3+3*t*t)*targets[i+1]+(t**3-t*t)*h[i]*m[i+1]


def components(o,p,center):
    q=PARAM['shared_mapping'];side=1 if p.x>=0 else -1
    znew=monotone_map(p.z,q['z_knots_m'],q['z_targets_m'])
    zgate=q['eye_x_z_gate_m'];w=smooth(zgate[0],zgate[1],p.z)*(1-smooth(zgate[2],zgate[3],p.z))
    xnew=side*monotone_map(abs(p.x),q['x_knots_m'],q['x_targets_m'])
    eye=Vector(((xnew-p.x)*w,0,znew-p.z))
    w=smooth(.018,.035,p.z)*(1-smooth(.075,.095,p.z))
    jaw=Vector((-p.x*q['jaw_width_fraction']*w,0,0))
    simplify=Vector()
    if 'head_skin' in o.name:
        c=PARAM['cheek']
        cw=(1-smooth(*c['x_gate_m'],abs(p.x)))*smooth(*c['center_exclusion_m'],abs(p.x))*smooth(*c['lower_z_gate_m'],p.z)*(1-smooth(*c['upper_z_gate_m'],p.z))*smooth(.025,.060,-p.y)
        cy=-c['front_y_depth_m']*math.sqrt(max(.01,1-(p.x/c['ellipse_x_radius_m'])**2))
        jaw.x+=p.x*c['lower_width_fraction']*cw
        jaw.y+=(cy-p.y)*c['blend_fraction']*cw
        n=PARAM['nose'];w=gauss(p.x,n['sigma_x_m'])*gauss(p.z-n['center_z_m'],n['sigma_z_m'])*smooth(*n['lower_z_gate_m'],p.z)*(1-smooth(*n['upper_z_gate_m'],p.z))*smooth(.025,.070,-p.y)
        simplify.y=min(n['maximum_depth_retraction_m'],max(0,n['plane_y_m']-p.y)*n['depth_fraction'])*w
        m=PARAM['mouth'];w=gauss(p.x,m['sigma_x_m'])*gauss(p.z-m['center_z_m'],m['sigma_z_m'])*smooth(*m['lower_z_gate_m'],p.z)*(1-smooth(*m['upper_z_gate_m'],p.z))*smooth(.035,.070,-p.y)
        simplify.y+=min(m['maximum_depth_retraction_m'],max(0,m['plane_y_m']-p.y)*m['depth_fraction'])*w
    return [eye,jaw,simplify]


def metrics():
    skin=next(o for o in shape.meshes() if 'head_skin' in o.name)
    eyes=shape.metrics(skin,shape.points(skin))
    r={'eyes':eyes,'helpers':{}}
    for o in shape.meshes():
        if o==skin:continue
        q=shape.points(o);r['helpers'][o.name]={'x_width_m':max(p.x for p in q)-min(p.x for p in q),'z_height_m':max(p.z for p in q)-min(p.z for p in q),'center':[sum(p[j] for p in q)/len(q) for j in range(3)]}
    return r


def build():
    assert sha(INPUT)==PARAM['input_sha256'];bpy.ops.wm.open_mainfile(filepath=str(INPUT))
    baseline=shape.snapshot();images=previous.current.previous.hashes();old_metrics=metrics()
    before={o.name:shape.points(o) for o in shape.meshes()};records=[]
    for o in shape.meshes():
        basis=o.data.shape_keys.key_blocks[0];keys=[];center=sum(before[o.name],Vector())/len(before[o.name])
        for name in KEYS:
            if o.name!='CC0_head_skin_UNAPPROVED' and name==KEYS[2]:continue
            k=o.shape_key_add(name=name);k.relative_key=basis
            for a,b in zip(basis.data,k.data):b.co=a.co
            keys.append((name,k))
        for i,p in enumerate(before[o.name]):
            ds=components(o,p,center)
            assert sum(ds,Vector()).length<=PARAM['maximum_authored_combined_displacement_m']
            changed=False
            for name,k in keys:
                d=ds[KEYS.index(name)]
                if d.length>1e-8:k.data[i].co+=d;changed=True
            if changed:records.append((o.name,i,o.data.attributes['source_vertex_index'].data[i].value))
    switches(PARAM['key_values']);assert clean(shape.snapshot())==clean(baseline)
    stats=shape.prior.prior.prior.prior.audit(before)
    (HERE/'geometry_audit.json').write_text(json.dumps({'stats':stats,'scope':'Control polygon fan checks only; not full subdivided contact/intersection/rig approval.'},indent=2)+'\n')
    for x in stats.values():assert x['new_flipped_fan_triangles']==x['degenerate_fan_triangles']==x['nonfinite_coordinates']==0,x
    assert previous.current.previous.hashes()==images
    OUT.mkdir(exist_ok=True)
    for v in ['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']:shape.render(v,'after_'+v)
    switches([0,0,0]);shape.render('front','before_front');switches(PARAM['key_values'])
    mats={o.name:o.data.materials[0] for o in shape.meshes()}
    for o in shape.meshes():
        m=bpy.data.materials.new('AnimeProportion_Clay_'+o.name);m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.55,.55,.55,1);bs.inputs['Roughness'].default_value=.8;o.data.materials[0]=m
    switches([0,0,0]);shape.render('front','clay_before_front');switches(PARAM['key_values'])
    for v in ['front','three_quarter','three_quarter_opposite']:shape.render(v,'clay_after_'+v)
    for o in shape.meshes():o.data.materials[0]=mats[o.name]
    assert previous.current.previous.hashes()==images
    shape.prior.prior.prior.prior.previous.original.utils.set_view('three_quarter')
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    r={'input_sha256':sha(INPUT),'output_sha256':sha(OUTPUT),'baseline_snapshot':baseline,'saved_snapshot':shape.snapshot(),'old_keys_topology_uv_preserved':True,'active_packed_image_hashes':images,'image_bytes_and_existing_materials_unchanged':True,'before_metrics':old_metrics,'after_metrics':metrics(),'local_change_audit':stats,'requested_support_samples':len(records),'paid_submissions':0,'spent_credits':0,'game_integration':False,'scope':'Anime proportion direction study, not accepted face/rig/game/device artwork.'}
    (HERE/'build_result.json').write_text(json.dumps(r,indent=2)+'\n')
    with (HERE/'vertex_changes.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['object','source_index','local_index','before_x','before_y','before_z','after_x','after_y','after_z','delta_x','delta_y','delta_z'])
        after={o.name:shape.points(o) for o in shape.meshes()}
        for name,i,src in records:
            a=before[name][i];b=after[name][i];w.writerow([name,src,i,*a,*b,*(b-a)])
    print('ANIME_PROPORTION_BUILT',json.dumps(stats))


def verify():
    r=json.loads((HERE/'build_result.json').read_text());assert sha(INPUT)==r['input_sha256'] and sha(OUTPUT)==r['output_sha256'];bpy.ops.wm.open_mainfile(filepath=str(OUTPUT))
    assert shape.snapshot()==r['saved_snapshot'] and clean(shape.snapshot())==clean(r['baseline_snapshot'])
    assert previous.current.previous.hashes()==r['active_packed_image_hashes']
    switches([0,0,0]);before={o.name:shape.points(o) for o in shape.meshes()};switches(PARAM['key_values'])
    assert shape.prior.prior.prior.prior.audit(before)==r['local_change_audit']
    assert metrics()==r['after_metrics']
    with (HERE/'vertex_changes.csv').open() as f:rows=list(csv.DictReader(f))
    after={o.name:shape.points(o) for o in shape.meshes()}
    for row in rows:
        name=row['object'];i=int(row['local_index']);a=before[name][i];b=after[name][i]
        for prefix,p in [('before',a),('after',b),('delta',b-a)]:assert all(abs(float(row[prefix+'_'+axis])-p[j])<1e-12 for j,axis in enumerate('xyz'))
    assert not bpy.data.libraries and not any(o.type=='ARMATURE' for o in bpy.context.scene.objects)
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE' and i.users)
    shape.render('three_quarter','after_three_quarter_reopened')
    (HERE/'reopen_result.json').write_text(json.dumps({'output_sha256':sha(OUTPUT),'old_keys_topology_uv_equal':True,'new_keys_preserved':True,'image_bytes_and_materials_preserved':True,'geometry_audit_metrics_csv_equal':True,'external_blend_dependencies':0,'armatures':0,'scope':'File/control persistence only, not source likeness, full contact/self-intersection, rig/game/device or producer acceptance.'},indent=2)+'\n');print('ANIME_PROPORTION_REOPENED')


if __name__=='__main__':{'build':build,'verify':verify}[sys.argv[sys.argv.index('--')+1]]()
