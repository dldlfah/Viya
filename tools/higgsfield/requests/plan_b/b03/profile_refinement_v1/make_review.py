"""Assemble unretouched diagnostic renders and source crops at fixed crop rectangles."""
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
OLD=HERE.parent/'anime_face_rebuild_v1'
OUT=HERE/'review'
FONT=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17)
VIEWS=['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']
CROPS={'front':(105,245,407,485),'screen_left_profile':(46,230,312,480),'screen_right_profile':(200,230,466,480)}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def decoded(path):return Image.open(path).convert('RGBA').tobytes()
def panel(canvas,path,x,y,label,crop=None,size=(398,320)):
    im=Image.open(path).convert('RGBA')
    if crop:im=im.crop(crop)
    scale=min(size[0]/im.width,size[1]/im.height)
    im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
    ImageDraw.Draw(canvas).text((x,y),label,font=FONT,fill='black')
    canvas.paste(im,(x+(size[0]-im.width)//2,y+30),im)

def main():
    b=json.loads((HERE/'build_result.json').read_text());r=json.loads((HERE/'reopen_result.json').read_text())
    assert sha(HERE/'viya_profile_refinement.blend')==b['model_sha256']==r['model_sha256']
    assert sha(OLD/'viya_anime_face_rebuild.blend')==b['input_model_sha256']
    refs=json.loads((HERE.parent/'face_reference_v1/face_landmarks.json').read_text())['references']
    for ref in refs:assert sha(ROOT/ref['path'])==ref['sha256']
    a=np.array(Image.open(OUT/'basis_front_reproduced.png').convert('RGBA')).astype(int)
    old=np.array(Image.open(OLD/'review/color_front.png').convert('RGBA')).astype(int)
    diff=np.abs(a-old)
    baseline_diff={'different_pixels':int(np.any(diff,axis=-1).sum()),'total_pixels':int(a.shape[0]*a.shape[1]),'maximum_channel_byte_difference':int(diff.max()),'alpha_equal':bool(np.all(diff[:,:,3]==0))}
    assert diff.max()<=1 and baseline_diff['alpha_equal']
    assert decoded(OUT/'color_three_quarter_reopened.png')==decoded(OUT/'color_three_quarter.png')
    byid={x['id']:x for x in refs}
    c=Image.new('RGB',(1260,1190),(241,238,232))
    for col,v in enumerate(['front','screen_left_profile','screen_right_profile']):
        ref=byid[v]
        panel(c,ROOT/ref['path'],col*420+8,8,'SOURCE / '+v,ref['inspection_crop_xyxy'])
        panel(c,OLD/'review'/('color_'+v+'.png'),col*420+8,380,'BEFORE / '+v,CROPS[v])
        panel(c,OUT/('color_'+v+'.png'),col*420+8,752,'CURRENT / '+v,CROPS[v])
    draw=ImageDraw.Draw(c)
    draw.text((12,1125),'Same camera, lighting and crops before/after. Whole-head cage; original source texture/UV unchanged.',font=FONT,fill='black')
    draw.text((12,1155),'WIP: mouth-area planes, eye depth/expression and chin/neck transitions remain incomplete.',font=FONT,fill='black')
    c.save(OUT/'profile_refinement_comparison.png',optimize=True)
    for tag in ['color','clay']:
        c=Image.new('RGB',(1536,1040),(223,220,214))
        for i,v in enumerate(VIEWS):panel(c,OUT/(tag+'_'+v+'.png'),i%3*512+8,i//3*500+8,tag.upper()+' / '+v,size=(392,450))
        ImageDraw.Draw(c).text((12,1010),'Blender head study only; no Godot/device run or face/producer approval.',font=FONT,fill='black')
        c.save(OUT/(tag+'_views.png'),optimize=True)
    c=Image.new('RGB',(1260,820),(241,238,232))
    for i,v in enumerate(['three_quarter','three_quarter_opposite','game_high_angle']):
        crop=(80,225,432,490) if v!='game_high_angle' else None
        panel(c,OLD/'review'/('clay_'+v+'.png'),i*420+8,8,'BEFORE CLAY / '+v,crop,size=(398,335))
        panel(c,OUT/('clay_'+v+'.png'),i*420+8,410,'CURRENT CLAY / '+v,crop,size=(398,335))
    c.save(OUT/'clay_before_after.png',optimize=True)
    result={'status':'PROFILE_CAGE_REFINEMENT_WIP','basis_zero_render_decoded_rgba_equal_to_input':bool(np.all(diff==0)),
        'basis_zero_render_difference':baseline_diff,
        'reopened_active_render_decoded_rgba_equal':True,'four_reference_sha256_unchanged':True,
        'input_model_sha256_unchanged':True,'eyes_and_mouth_front_xz_unchanged_above_z_m':.065,
        'paid_submissions':0,'spent_credits':0,'full_face_visual_pass':False,'producer_acceptance':False,'game_integration':False,
        'review_findings':[
          'Lower chin lifted and lower jaw narrowed as part of one reversible cage. Eye size/layout and source pixels unchanged.',
          'Profile nose projection moves lower; lower face recedes less. This is authored stylization, not anatomical calibration.',
          'Source eye expression is still a frontal color projection; independent ocular/lid geometry and lateral expression need more work.',
          'Visible upper-lid creases/partial brows, eye wall depth and chin/neck transition remain incomplete. Hair/body/rig have not been added.',
          'Horizontal highlights/coarse planes are still visible around the mouth in clay. Local profile correction is not whole-face acceptance; refine those surfaces before approval.',
          'Clay multi-view inspection is independent of color/texture registration. Mesh persistence checks do not establish full likeness or self-intersection clearance.'
        ],
        'next':'Keep the current cage reversible. Refine residual mouth-area planes plus eye/eyelid volume and three-quarter expression against the source, retaining anime eye size. Re-check the profile/clay before face05; do not conceal with color or lighting.'}
    (HERE/'review_result.json').write_text(json.dumps(result,indent=2)+'\n')
    Path('/mnt/data').mkdir(parents=True,exist_ok=True)
    shutil.copy2(OUT/'profile_refinement_comparison.png','/mnt/data/VIYA_profile_refinement_review.png')
    print(json.dumps({'model_sha256':b['model_sha256'],'review_export':'/mnt/data/VIYA_profile_refinement_review.png','reopened_rgba_identical':True,'basis_zero_difference':baseline_diff}))

if __name__=='__main__':main()
