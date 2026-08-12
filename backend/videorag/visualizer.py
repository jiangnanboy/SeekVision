"""VideoRAG result visualization — rag.show()"""

import os
from PIL import Image, ImageDraw

COLORS = {
    "person":(0,255,0),"car":(255,50,50),"truck":(255,80,0),"bottle":(0,150,255),
    "cup":(0,200,255),"chair":(255,200,0),"dog":(255,165,0),"cat":(200,100,255),
    "horse":(255,255,0),"bus":(255,0,100),"motorcycle":(0,255,200),"whole_image":(100,100,100),
}
DEFAULT_COLOR = (0, 255, 200)


def show_results(results, save=None, max_show=5):
    if save:
        os.makedirs(save, exist_ok=True)
    shown = 0
    for r in results[:max_show]:
        path = r.get("image_path", "")
        if not os.path.exists(path):
            continue
        img = Image.open(path).copy()
        if img.mode != "RGB":
            img = img.convert("RGB")
        draw = ImageDraw.Draw(img)
        bbox = r.get("bbox", [])
        label = r.get("label", "")
        score = r.get("score", 0)
        w, h = img.size
        is_whole = (label == "whole_image" or (bbox and bbox == [0, 0, w, h]))
        if bbox and len(bbox) == 4 and not is_whole:
            x1, y1, x2, y2 = bbox
            color = COLORS.get(label, DEFAULT_COLOR)
            draw.rectangle([x1-1, y1-1, x2+1, y2+1], outline=(0,0,0), width=4)
            draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
            text = f" {label} {score:.2f} "
            try:
                tb = draw.textbbox((0,0), text); tw = tb[2]-tb[0]; th = tb[3]-tb[1]
            except:
                tw = len(text)*8; th = 14
            ly = y1-th-6
            if ly < 0: ly = y1+4
            draw.rectangle([x1, ly, x1+tw+8, ly+th+6], fill=(0,0,0))
            draw.text((x1+4, ly+2), text, fill=color)
            cl = min(20, (x2-x1)//4, (y2-y1)//4)
            for cx,cy,dx,dy in [(x1,y1,1,1),(x2,y1,-1,1),(x1,y2,1,-1),(x2,y2,-1,-1)]:
                draw.line([(cx,cy),(cx+cl*dx,cy)], fill=color, width=3)
                draw.line([(cx,cy),(cx,cy+cl*dy)], fill=color, width=3)
        bar_h = 35
        draw.rectangle([0, h-bar_h, w, h], fill=(0,0,0))
        sw = int(score*(w-20))
        sc = (0,255,0) if score>0.7 else (255,255,0) if score>0.4 else (255,100,0)
        draw.rectangle([10, h-bar_h+5, 10+sw, h-bar_h+12], fill=sc)
        info = f"score: {score:.4f} | {label} | {os.path.basename(path)}"
        draw.text((10, h-bar_h+15), info, fill=(255,255,255))
        ts = r.get("timestamp","")
        if ts: draw.text((w-120, h-bar_h+15), f"t={ts}", fill=(255,255,0))
        if save:
            fname = f"result_{shown:02d}_{os.path.basename(path)}"
            out_path = os.path.join(save, fname)
            img.save(out_path)
            print(f"  Saved: {out_path}")
        else:
            img.show()
        shown += 1
    if shown == 0:
        print("[VideoRAG] No results to visualize.")
    elif save:
        print(f"[VideoRAG] {shown} annotated images saved to {save}/")
