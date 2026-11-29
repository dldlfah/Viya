"""Unretouched source and before/after render boards for the continued face."""
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
PARENT=HERE.parent/'profile_refinement_v1'
OUT=HERE/'review'
spec=importlib.util.spec_from_file_location('board_helpers',PARENT/'make_review.py')
B=importlib.util.module_from_spec(spec);spec.loader.exec_module(B)
VIEWS=B.VIEWS
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pixels(p):return Image.open(p).convert('RGBA').tobytes()

def main():
    build=json.loads((HERE/'build_result.json').read_text());reopen=json.loads((HERE/'reopen_result.json').read_text())
    assert sha(HERE/'viya_surface_refinement.blend')==build['model_sha256']==reopen['model_sha256']
    assert sha(PARENT/'viya_profile_refinement.blend')==build['input_sha256']
    assert pixels(OUT/'color_three_quarter.png')==pixels(OUT/'color_three_quarter_reopened.png')
    refs=json.loads((HERE.parent/'face_reference_v1/face_landmarks.json').read_text())['references']
    for ref in refs:assert sha(ROOT/ref['path'])==ref['sha256']
    byid={x['id']:x for x in refs}
    c=Image.new('RGB',(1260,1200),(241,238,232))
    front_crop=(105,245,407,485);oblique_crop=(80,245,382,485)
    for row,(source,tag,crop) in enumerate([('front','color_front',front_crop),('screen_left_profile','clay_three_quarter',oblique_crop),('screen_right_profile','color_three_quarter',oblique_crop)]):
        ref=byid[source];y=row*375+8
        B.panel(c,ROOT/ref['path'],8,y,'SOURCE / '+source,ref['inspection_crop_xyxy'])
        B.panel(c,PARENT/'review'/(tag+'.png'),428,y,'BEFORE / '+tag,crop)
        B.panel(c,OUT/(tag+'.png'),848,y,'CURRENT / '+tag,crop)
    d=ImageDraw.Draw(c);d.text((12,1135),'Before/current use identical cameras, lights and crop rectangles. Source perspectives differ.',font=B.FONT,fill='black')
    d.text((12,1165),'WIP: original eye size/layout kept. No hair/body/rig or producer/game approval.',font=B.FONT,fill='black')
    c.save(OUT/'surface_refinement_comparison.png',optimize=True)
    c=Image.new('RGB',(1260,820),(241,238,232))
    for col,v in enumerate(['front','three_quarter','three_quarter_opposite']):
        crop=front_crop if v=='front' else (80,235,432,485)
        B.panel(c,PARENT/'review'/('clay_'+v+'.png'),col*420+8,8,'BEFORE / '+v,crop,size=(398,335))
        B.panel(c,OUT/('clay_'+v+'.png'),col*420+8,410,'CURRENT / '+v,crop,size=(398,335))
    c.save(OUT/'clay_before_after.png',optimize=True)
    for tag in ['clay','color']:
        c=Image.new('RGB',(1536,1040),(223,220,214))
        for i,v in enumerate(VIEWS):B.panel(c,OUT/(tag+'_'+v+'.png'),i%3*512+8,i//3*500+8,tag.upper()+' / '+v,size=(392,450))
        ImageDraw.Draw(c).text((12,1010),'Blender study only. 55-degree image is not a Godot or device execution result.',font=B.FONT,fill='black')
        c.save(OUT/(tag+'_views.png'),optimize=True)
    review={'status':'MOUTH_EYE_SURFACE_REFINEMENT_WIP','input_and_four_reference_hashes_unchanged':True,
        'reopened_decoded_rgba_identical':True,'all_xz_and_source_uv_attributes_unchanged':True,
        'original_basis_and_profile_key_unchanged':True,'new_relative_key_default':1,
        'visual_findings':[
          'The horizontal mouth-area highlight bands are reduced in neutral clay; the old centralized depth and doubled lip-ridge pattern are replaced locally by one continuous nose/mouth skin patch.',
          'The existing eye openings retain all frontal X/Z coordinates. Skin rims and inner caps have a gentler depth transition and less exaggerated ring/bulge.',
          'Original source pixels, mask, UV, topology and existing keys stay unchanged. No new painted face, realistic eye shrink or lighting change is used.',
          'Small mouth-center/philtrum transitions and the nose/upper-lip silhouette still need whole-face review.',
          'Partial brows/upper-crease projections, source occlusion/color-mask boundaries and lower-face/neck transition remain incomplete. The source drawings are not calibrated orthographic views.',
          'Independent eyeballs, eyelid deformation/face rig, hair/body/weapon and producer acceptance are absent.'
        ],
        'next':'Compare the entire face as one head: mouth-center/philtrum and profile, eye expression and source color-mask boundaries in front/both obliques/profiles/55deg. Refine the actual remaining defects before face05; keep size/layout and existing keys reversible.',
        'paid_submissions':0,'spent_credits':0,'full_face_visual_pass':False,'producer_acceptance':False,'game_integration':False,
        'scope':'Evaluated mesh, boundary wall gap and persistence checks; not full self-intersection, skinning, game/device performance or source-likeness approval.'}
    (HERE/'review_result.json').write_text(json.dumps(review,indent=2)+'\n')
    Path('/mnt/data').mkdir(parents=True,exist_ok=True)
    shutil.copy2(OUT/'surface_refinement_comparison.png','/mnt/data/VIYA_surface_refinement_review.png')
    print(json.dumps({'model_sha256':build['model_sha256'],'review':'/mnt/data/VIYA_surface_refinement_review.png','reopened_decoded_rgba_equal':True}))

if __name__=='__main__':main()
