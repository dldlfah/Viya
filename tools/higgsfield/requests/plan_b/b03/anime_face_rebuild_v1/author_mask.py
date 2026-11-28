"""Native-source semantic mask only; the color source PNG is never rewritten."""
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

H=Path(__file__).resolve().parent
R=H.parents[5]
reg=json.loads((H/'source_registration.json').read_text())
src=R/reg['source_front']
assert hashlib.sha256(src.read_bytes()).hexdigest()==reg['source_sha256']
im=Image.open(src).convert('RGB');rgb=np.array(im)
base=Image.new('L',im.size);d=ImageDraw.Draw(base);d.polygon([tuple(p) for p in reg['visible_face_mask_px']],fill=255)
guard=Image.new('L',im.size);d=ImageDraw.Draw(guard)
for e in reg['source_eyes']:
    poly=e['upper']+list(reversed(e['lower']))
    d.polygon([tuple(p) for p in poly],fill=255);d.line([tuple(p) for p in poly+[poly[0]]],fill=255,width=3)
for brow in reg['source_brows']:d.line([tuple(p) for p in brow],fill=255,width=4)
for crease in reg['source_upper_creases']:d.line([tuple(p) for p in crease],fill=255,width=5)
d.line([tuple(p) for p in reg['source_mouth']],fill=255,width=10)
d.ellipse((763,195,778,208),fill=255)
g=np.array(guard)>0
# Limit exclusion to dark brown source pixels outside actual facial feature bands.
hair=(rgb[:,:,0]<195)&(rgb[:,:,1]<145)&~g
mask=np.maximum(np.array(base),np.array(guard));mask[hair]=0
image=Image.fromarray(mask).filter(ImageFilter.GaussianBlur(.65));image.save(H/'source_skin_mask.png',optimize=True)
palette=np.median(rgb[211:217,770:779].reshape(-1,3),axis=0)/255
linear=np.where(palette<=.04045,palette/12.92,((palette+.055)/1.055)**2.4)
(H/'source_mask_record.json').write_text(json.dumps({'source_sha256':reg['source_sha256'],'mask_sha256':hashlib.sha256((H/'source_skin_mask.png').read_bytes()).hexdigest(),'size_px':list(im.size),'color_source_unchanged':True,'mask_nonzero_pixels':int(np.count_nonzero(np.array(image))),'dark_hair_rejection_outside_feature_guards':int(np.count_nonzero(hair&(np.maximum(np.array(base),np.array(guard))>0))),'underpaint_linear_rgb':linear.tolist(),'method':'Visible-face polygon plus source eye/brow/mouth/nose guard bands; reject dark brown pixels outside guards. Gaussian .65px native-source mask feather. No color redraw, upscale, inferred hair/skin detail or source image rewrite.','limitations':'This mask is an authored segmentation. Protected feature bands may still include small source occlusions; inspect all views.'},indent=2)+'\n')
print('SOURCE_MASK_CREATED')
