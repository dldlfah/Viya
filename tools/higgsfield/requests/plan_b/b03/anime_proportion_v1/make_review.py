"""Evidence boards and preservation checks; no face retouching or likeness score."""
import hashlib
import importlib.util
import json
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PREV = HERE.parent / 'lip_chin_refinement_v1'
OUT = HERE / 'review'
spec = importlib.util.spec_from_file_location('prior_face_review', PREV / 'make_review.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
panel, FONT = old.panel, old.FONT


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    b = json.loads((HERE / 'build_result.json').read_text())
    r = json.loads((HERE / 'reopen_result.json').read_text())
    assert sha(PREV / 'viya_lip_chin_refinement.blend') == b['input_sha256']
    assert sha(HERE / 'viya_anime_proportion.blend') == b['output_sha256'] == r['output_sha256']
    refs = json.loads((HERE.parent / 'face_reference_v1/face_landmarks.json').read_text())['references']
    for ref in refs:
        assert sha(ROOT / ref['path']) == ref['sha256']
    links = json.loads((PREV / 'texture_links.json').read_text())['images']
    for link in links:
        assert sha(ROOT / link['path']) == link['sha256']
    assert b['active_packed_image_hashes'] == json.loads((PREV / 'build_result.json').read_text())['active_packed_image_hashes']
    (HERE / 'texture_links.json').write_text(json.dumps({'images': links, 'scope': 'Same PNG bytes and UV; projected appearance changes with geometry. No new raster bake.'}, indent=2) + '\n')
    for a, c in [(OUT/'before_front.png', PREV/'review/after_front.png'), (OUT/'after_three_quarter.png', OUT/'after_three_quarter_reopened.png')]:
        x, y = Image.open(a).convert('RGBA'), Image.open(c).convert('RGBA')
        assert x.size == y.size and x.tobytes() == y.tobytes(), str(a)
    ratios = {}
    for eye in ['eye_left', 'eye_right']:
        a, c = b['before_metrics']['eyes'][eye], b['after_metrics']['eyes'][eye]
        ratios[eye] = {dim: {'before_mm': a[dim+'_m']*1000, 'after_mm': c[dim+'_m']*1000, 'ratio': c[dim+'_m']/a[dim+'_m']} for dim in ['width', 'height']}
    source = ROOT / 'assets/characters/plan_b_viya/candidate_03/references/front.png'
    c = Image.new('RGB', (1380,570), (240,237,231))
    items = [(source, 'SOURCE DRAWING', (680,120,860,290)), (PREV/'review/after_front.png', 'R6 BEFORE', (105,250,407,485)), (OUT/'after_front.png', 'R7 PROPORTION STUDY', (105,250,407,485))]
    for i, (path,label,crop) in enumerate(items):
        panel(c,path,(i*460+8,8),label,crop=crop,size=(440,420))
    d = ImageDraw.Draw(c)
    q = ratios['eye_left']
    d.text((12,485),f"Eye control opening: width {q['width']['ratio']:.3f}x / height {q['height']['ratio']:.3f}x vs R6. Same materials/camera.",font=FONT,fill='black')
    d.text((12,520),'NOT ACCEPTED: remaining cheek/nose/mouth shape and expression gap. Hair/body unmade. No game integration.',font=FONT,fill='black')
    c.save(OUT/'source_before_after.png', optimize=True)
    c = Image.new('RGB',(1536,1040),(222,219,213))
    for i,v in enumerate(['front','three_quarter','three_quarter_opposite']):
        panel(c,PREV/'review'/('after_'+v+'.png'),(i*512+8,8),'R6 / '+v,size=(384,460))
        panel(c,OUT/('after_'+v+'.png'),(i*512+8,508),'R7 STUDY / '+v,size=(384,460))
    c.save(OUT/'paired_views.png',optimize=True)
    c = Image.new('RGB',(1536,1040),(222,219,213))
    for i,v in enumerate(['front','three_quarter','three_quarter_opposite','screen_left_profile','screen_right_profile','game_high_angle']):
        panel(c,OUT/('after_'+v+'.png'),((i%3)*512+8,(i//3)*500+8),v,size=(384,460))
    c.save(OUT/'surface_views.png',optimize=True)
    c = Image.new('RGB',(1536,540),(222,219,213))
    for i,(n,label) in enumerate([('clay_before_front','CLAY R6'),('clay_after_front','CLAY R7'),('clay_after_three_quarter','CLAY R7 OBLIQUE')]):
        panel(c,OUT/(n+'.png'),(i*512+8,8),label,size=(384,460))
    ImageDraw.Draw(c).text((12,510),'Actual shape change. Gray material does not establish source likeness or surface-contact approval.',font=FONT,fill='black')
    c.save(OUT/'clay_comparison.png',optimize=True)
    result = {'status':'ANIME_PROPORTION_DIRECTION_STUDY_NOT_FACE_ACCEPTED', 'geometry_ratios':ratios, 'authored_not_source_calibrated':True, 'four_source_hashes_match':True, 'input_blend_unchanged':True, 'old_controls_topology_all_uv_preserved':True, 'packed_image_bytes_unchanged':True, 'zero_new_keys_front_matches_input_rgba':True, 'reopened_rgba_equal':True, 'visual_findings':['Eye opening is visibly larger than R6; coherent shared deformation avoids the exposed helper discs from trial03.', 'Cheek/nose/mouth silhouette and overall expression still differ from the drawing. This is not a finished anime face.', 'The final local cheek fill reduces the hollow but the oblique cheek contour still protrudes; the face is visually unaccepted. Profiles are cross-checks, not calibrated source reconstructions.'], 'rejected_trial_archive':'rejected_trials.zip', 'rejected_trials':['trial01_orbit_ridge','trial02_bridge_fold','trial03_exposed_helpers','trial04_broad_field_fold','trial05_shared_map_cheeks'], 'next':'Reconstruct the connected cheek/nose/mouth and eye contours around the drawing proportions; keep the intended anime exaggeration rather than human-normalizing the eyes. Recheck geometry and paint together.', 'paid_submissions':0, 'spent_credits':0, 'game_integration':False, 'producer_face_accepted':False, 'scope':'Control and file persistence PASS only. No full surface contact/self-intersection, rig, game or device acceptance.'}
    (HERE/'review_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'output_sha256':b['output_sha256'],'geometry_ratios':ratios,'status':result['status']}))


if __name__ == '__main__':
    main()
