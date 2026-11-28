"""Unretouched source/new-surface comparison and delivery evidence."""
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

H=Path(__file__).resolve().parent
ROOT=H.parents[5]
OUT=H/'review'
OLD=H.parent/'anime_proportion_v1'
FONT=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def panel(c,path,origin,label,crop=None,size=(420,350)):
    im=Image.open(path).convert('RGBA')
    if crop:im=im.crop(crop)
    im.thumbnail(size,Image.Resampling.LANCZOS)
    # Uniform display enlargement only; do not retouch, warp or blend faces.
    scale=min(size[0]/im.width,size[1]/im.height);im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
    x,y=origin;ImageDraw.Draw(c).text((x,y),label,font=FONT,fill='black')
    c.paste(im,(x+(size[0]-im.width)//2,y+32),im)


def main():
    b=json.loads((H/'build_result.json').read_text());r=json.loads((H/'reopen_result.json').read_text())
    assert sha(H/'viya_anime_face_rebuild.blend')==b['model_sha256']==r['model_sha256']
    refs=json.loads((H.parent/'face_reference_v1/face_landmarks.json').read_text())['references']
    for ref in refs:assert sha(ROOT/ref['path'])==ref['sha256']
    assert sha(OLD/'viya_anime_proportion.blend')=='b486e809f1db0412d6af6e4786f404e18cc3c6b54ed5f21968af6d3297840e1a'
    a=Image.open(OUT/'color_three_quarter.png').convert('RGBA');d=Image.open(OUT/'color_three_quarter_reopened.png').convert('RGBA');assert a.size==d.size and a.tobytes()==d.tobytes()
    face=(105,245,407,485)
    c=Image.new('RGB',(1380,940),(241,238,232))
    items=[(ROOT/'assets/characters/plan_b_viya/candidate_03/references/front.png','VIYA SOURCE / unchanged',(680,120,860,290)),(OLD/'review/after_front.png','PREVIOUS R7 / unaccepted',face),(OUT/'color_front.png','NEW SURFACE + SOURCE COLOR',face),(OUT/'clay_front.png','NEW SURFACE / neutral clay',face),(OUT/'color_three_quarter.png','NEW SURFACE / oblique',(80,245,382,485)),(OUT/'clay_three_quarter.png','NEW SURFACE / oblique clay',(80,245,382,485))]
    for i,(path,label,crop) in enumerate(items):panel(c,path,((i%3)*460+10,(i//3)*440+8),label,crop,size=(440,350))
    dr=ImageDraw.Draw(c);dr.text((12,887),'Work in progress: no hair/body/rig. Eye/lid depth, oblique silhouette and color edges still need refinement.',font=FONT,fill='black');dr.text((12,915),'New geometry and new UV; color comparison is not a geometry-only experiment. No producer/game approval.',font=FONT,fill='black')
    c.save(OUT/'face_rebuild_comparison.png',optimize=True)
    c=Image.new('RGB',(1536,1040),(223,220,214))
    views=['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']
    for i,v in enumerate(views):panel(c,OUT/('color_'+v+'.png'),((i%3)*512+8,(i//3)*500+8),'COLOR / '+v,size=(392,450))
    ImageDraw.Draw(c).text((12,1010),'55-degree image is a Blender head study, not Godot/game/device validation.',font=FONT,fill='black');c.save(OUT/'color_views.png',optimize=True)
    c=Image.new('RGB',(1536,1040),(223,220,214))
    for i,v in enumerate(views):panel(c,OUT/('clay_'+v+'.png'),((i%3)*512+8,(i//3)*500+8),'CLAY / '+v,size=(392,450))
    c.save(OUT/'clay_views.png',optimize=True)
    c=Image.new('RGB',(1260,850),(241,238,232))
    byid={x['id']:x for x in refs}
    crops={'front':face,'screen_left_profile':(46,230,312,480),'screen_right_profile':(200,230,466,480)}
    for i,v in enumerate(['front','screen_left_profile','screen_right_profile']):
        ref=byid[v];panel(c,ROOT/ref['path'],(i*420+8,8),'SOURCE / '+v,tuple(ref['inspection_crop_xyxy']),size=(398,335))
        panel(c,OUT/('color_'+v+'.png'),(i*420+8,405),'NEW / '+v,crops[v],size=(398,335))
    ImageDraw.Draw(c).text((12,812),'Uncalibrated drawings: source pose/perspective differ. Profile likeness remains incomplete.',font=FONT,fill='black');c.save(OUT/'profile_comparison.png',optimize=True)
    mask=Image.open(H/'source_skin_mask.png')
    known={name:{'source_px':xy,'mask_byte':int(mask.getpixel(tuple(xy)))} for name,xy in [('left_iris',[727,182]),('right_iris',[809,174]),('left_glint',[737,178]),('nose_mark',[770,202]),('mouth_arch',[772,224])]}
    assert all(x['mask_byte']>128 for x in known.values())
    result={'status':'CONNECTED_FACE_REBUILD_WORKBASE_NOT_COMPLETE_FACE','new_construction_route_adopted_as_editable_workbase':True,'whole_face_visual_pass':False,'producer_face_accepted':False,'four_reference_hashes_unchanged':True,'previous_R7_unchanged':True,'reopened_decoded_rgba_identical':True,'known_source_feature_mask_visibility':known,'geometry_scope':'Independent connected skin rim/recessed eye wall/curved eye surface. Ears and neck are separate provisional context forms. No prior CC0/Meshy or rejected procedural surface imported.','visual_findings':['Previous cheek ledge/gaunt lower face is replaced by a continuous authored head surface.','Source eye/brow/mouth layout is carried by one similarity registration, rather than relocating individual features to old human anatomy.','Dark/lighter hair contamination and stale UV binding from local trials were rejected and corrected.','Horizontal side facet/shadow bands were resolved by actual angular support sampling; diagnostic subdivision/shadow-offset probes were not adopted.','The eye rim now connects through an actual recessed wall to its curved surface; the raised double-mouth-ridge trial was reduced.','Current eyelid/eye-volume and whole-face proportions, oblique cheek/chin silhouette, partial source brow/occlusion and color-mask edges remain incomplete.','The drawn source is uncalibrated and partly occluded. One 2D registration does not establish physical anatomical asymmetry or exact3D source camera.'], 'next':'Compare and refine the whole mature head proportions, eye expression and nose/mouth/chin silhouettes against front and both profile drawings, preserving the new eye wall and registered front layout. Repeat clay/color/multi-view checks before producer face acceptance.','paid_submissions':0,'spent_credits':0,'game_integration':False,'scope':'Mesh topology/file/UV persistence only. No full self-intersection/contact, skinning/animation, game/mobile performance or final art approval.'}
    result['rejected_trial_archive']='rejected_trials/'
    if (H/'rejected_trials/index.json').exists():result['rejected_trial_count']=len(json.loads((H/'rejected_trials/index.json').read_text())['archives'])
    (H/'review_result.json').write_text(json.dumps(result,indent=2)+'\n')
    export=Path('/mnt/data/VIYA_face_rebuild_review.png');shutil.copy2(OUT/'face_rebuild_comparison.png',export)
    print(json.dumps({'model_sha256':b['model_sha256'],'export':str(export),'status':result['status'],'mesh_objects':len(b['snapshot']),'vertices':sum(v['vertices'] for v in b['snapshot'].values()),'faces':sum(v['faces'] for v in b['snapshot'].values())}))


if __name__=='__main__':main()
