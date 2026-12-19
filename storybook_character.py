"""Original Wealth Factory storybook mascot: Pip, a friendly orange fox educator."""
import math

def draw_pip(d, t=0.0, pose="standing"):
    """Draw Pip directly into the 540x960 scene; no external image or paid asset."""
    cx, ground = 474, 822
    y = ground + math.sin(t * 2.2) * 3.0
    ink=(12,27,48); orange=(255,151,64); light=(255,190,112)
    white=(250,250,246); blue=(83,165,245); mint=(72,205,166)
    d.ellipse((cx-76,y-83,cx-14,y-28),fill=orange,outline=ink,width=5)
    d.ellipse((cx-79,y-73,cx-45,y-37),fill=white,outline=ink,width=3)
    d.rounded_rectangle((cx+23,y-126,cx+57,y-55),radius=13,fill=blue,outline=ink,width=4)
    d.ellipse((cx-37,y-28,cx-3,y-7),fill=ink)
    d.ellipse((cx+9,y-28,cx+43,y-7),fill=ink)
    d.ellipse((cx-39,y-133,cx+42,y-26),fill=blue,outline=ink,width=5)
    d.ellipse((cx-13,y-112,cx+19,y-49),fill=white)
    d.polygon([(cx-42,y-190),(cx-45,y-248),(cx-7,y-211)],fill=orange,outline=ink)
    d.polygon([(cx+7,y-211),(cx+47,y-250),(cx+42,y-188)],fill=orange,outline=ink)
    d.polygon([(cx-32,y-207),(cx-35,y-231),(cx-18,y-214)],fill=light)
    d.polygon([(cx+20,y-214),(cx+35,y-233),(cx+31,y-205)],fill=light)
    d.ellipse((cx-54,y-229,cx+54,y-137),fill=orange,outline=ink,width=5)
    d.ellipse((cx-31,y-177,cx+31,y-145),fill=white,outline=ink,width=2)
    d.ellipse((cx-31,y-193,cx-12,y-171),fill=white)
    d.ellipse((cx+12,y-193,cx+31,y-171),fill=white)
    d.ellipse((cx-23,y-194,cx-12,y-178),fill=ink)
    d.ellipse((cx+12,y-194,cx+23,y-178),fill=ink)
    d.ellipse((cx-4,y-171,cx+5,y-164),fill=ink)
    d.arc((cx-13,y-169,cx+14,y-148),10,165,fill=ink,width=3)
    d.ellipse((cx-43,y-174,cx-29,y-163),fill=(255,190,170))
    d.ellipse((cx+29,y-174,cx+43,y-163),fill=(255,190,170))
    d.ellipse((cx+14,y-105,cx+36,y-83),fill=(255,205,75),outline=ink,width=2)
    d.text((cx+20,y-104),"$",fill=ink)
    if pose in ("pointing","presenting"):
        d.line((cx-28,y-113,cx-53,y-148),fill=orange,width=13)
        d.ellipse((cx-62,y-159,cx-43,y-140),fill=orange,outline=ink,width=3)
    else:
        d.line((cx-28,y-111,cx-47,y-75),fill=orange,width=12)
        d.ellipse((cx-56,y-80,cx-39,y-63),fill=orange,outline=ink,width=3)
    d.polygon([(cx-23,y-137),(cx+23,y-137),(cx+16,y-123),(cx-16,y-123)],fill=mint,outline=ink)
