from functools import lru_cache
from pathlib import Path
import hashlib
import cv2
import numpy as np
from PIL import Image, ImageDraw
import pymupdf
from continuity_media import ROOT
from field_sound import Text, CHALK, SILVER
from shot_type import AA, line

MARK = ROOT / "blender/fonts/mondo-robotics.svg"
ORIGIN = "https://www.mondorobotics.com/cdn/shop/files/logo_transparent.svg?v=1788419346&width=600"
SIGNATURE = "6ee0d14e7f193ede221e875cccb4e402abbf98f096ce39cabcc6d1f6b7aab91c"
TITLES = {"01-transmission": "01", "02-leg": "02", "02-flex": "02F", "03-battery": "03",
          "04-body": "04", "05-boards": "05", "06-head": "06", "07-motion": "07",
          "08-assembly": "08", "beni_video1_teardown": "01"}
BOX = 80, 41, 632, 114


@lru_cache(1)
def symbol():
    src = MARK.read_bytes()
    if hashlib.sha256(src).hexdigest() != SIGNATURE:
        raise ValueError("Unverified Mondo Robotics SVG")
    with pymupdf.open(stream=src, filetype="svg") as doc:
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(8, 8), alpha=True)
        mask = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples).getchannel("A")
    height = 72 * AA
    alpha = mask.resize((round(height * mask.width / mask.height), height), Image.Resampling.LANCZOS)
    art = Image.new("RGBA", alpha.size, "white")
    art.putalpha(alpha)
    return art


@lru_cache(None)
def lockup(name):
    layer = Image.new("RGBA", (648 * AA, 128 * AA))
    pen = ImageDraw.Draw(layer)
    layer.alpha_composite(symbol(), (80 * AA, 41 * AA))
    pen.rectangle((420 * AA, 43 * AA, 420 * AA + 2, 111 * AA), fill=(196, 208, 212, 168))
    width = 442
    top = line("妙动科技", "cb", 36, CHALK, 1.6)
    product = line("Beni", "bold", 37, CHALK, -.4)
    unit = line("/ " + TITLES[name], "mono", 26, SILVER, .18)
    layer.alpha_composite(top, (width * AA, 41 * AA))
    layer.alpha_composite(product, (width * AA, 113 * AA-product.height))
    layer.alpha_composite(unit, (width * AA + product.width + 13 * AA, 112 * AA-unit.height))
    if layer.getbbox()[2] > BOX[2] * AA:
        raise ValueError((name, layer.getbbox()))
    stamp = np.array(layer.resize((648, 128), Image.Resampling.LANCZOS))
    alpha = stamp[..., 3].astype('f4') / 255
    target = stamp[:, :, 2::-1].astype('f4') * alpha[:, :, None]
    return target, alpha


@lru_cache(1)
def burn():
    def fall(x):
        x = np.clip(x, 0., 1.)
        return x*x*(3.-2.*x)
    y, x = np.ogrid[:206, :764]
    return (1.-.64*fall((762-x)/185.)*fall((205-y)/94.)).astype('f4')


def brand(img, name):
    art, alpha = lockup(name)
    patch = img[:206, :764]
    shade = burn()
    excess = np.maximum(0., patch.astype("f4")-19.)
    patch[:] = np.rint(patch - excess*(1.-shade[:, :, None])).astype("u1")
    site = patch[:128, :648]
    site[:] = np.rint(art + site*(1.-alpha[:, :, None])).astype("u1")
    return img


class Labels(Text):
    def t(self, s, *args, **kwargs):
        if not s.startswith("BENI ") or "/" not in s:
            super().t(s, *args, **kwargs)

    def top(self, en, cn, a=1., x=78, y=129, size=87, zh=65):
        super().top(en, cn, a, x, max(y, 141), size, zh)


@lru_cache(None)
def masks(name):
    _, alpha = lockup(name)
    parts = {}
    for key, (x, y, r, b) in {
        "logo": (79, 40, 152, 114), "letters": (171, 40, 400, 114),
        "cn": (441, 40, 598, 78), "product": (441, 81, 532, 115),
        "unit": (538, 81, 632, 115)}.items():
        window = alpha[y:b, x:r]
        yy, xx = np.where(window > .86)
        low, dark = np.where((window < .03) & (cv2.dilate(window, np.ones((7, 7), "u1")) > .95))
        if len(xx) < 90 or len(dark) < 65:
            raise ValueError(("mark", key))
        parts[key] = ((y+yy, x+xx), (y+low, x+dark))
    return parts


def contrast(pic, name):
    y = cv2.cvtColor(pic[:128, :648], cv2.COLOR_BGR2GRAY)
    return {key: round(float(y[fg].mean() - y[bg].mean()), 2) for key, (fg, bg) in masks(name).items()}


def visible(values):
    if set(values) != {"logo", "letters", "cn", "product", "unit"} or min(values.values()) < 55:
        raise ValueError(("brand contrast", values))
