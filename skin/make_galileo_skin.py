#!/usr/bin/env python3
"""Galileo's skin for the SDK plugin: jn106's realistic JN-106 panel (make_real_skin.py, GPL-3.0) recoloured blue, shrunk to sit
between BIG1990's wood cheeks, with the Galileo badge and the BIG1990 logo, plus an FX page for our delay and reverb.
Writes the MPC "Plugin Skins" folder (TUI.json, Q-Links.json, PNGs).

    make_galileo_skin.py <out dir>      default plugin/skins; previews in <out>/../skin-work/preview"""
import json
import os
import re
import shlex
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import make_real_skin as mr
from galileo_draw import CH, H, W, decorate, seg_img

F = (W - 2 * CH) / float(W)            # the panel is drawn 1280 wide: shrunk to fit between the cheeks
PH = round(H * F)
TY = (H - PH) // 2
BAR = (8, 8, 8)


def X(v):
    return CH + round(v * F)


def Y(v):
    return TY + round(v * F)


def sz(v):
    return max(1, round(v * F))


def place_tab(im):
    """A 1280x628 tab picture shrunk into the frame, then the wood, badge and logo."""
    bg = Image.new("RGB", (W, H), BAR)
    bg.paste(im.convert("RGB").resize((W - 2 * CH, PH), Image.LANCZOS), (CH, TY))
    return decorate(bg)


# ---------------------------------------------------------------- the FX page
def tab_fx():
    t = mr.Tab("FX")
    t.section(20, 580, "DELAY")
    t.add(kind="keyled", key="fx_dl_on", cx=90, cy=300, w=70, h=70, colour=mr.YELLOW)
    t.label(90, 300 - 35 - 52, "ON", 17)
    mr.slider_at(t, "fx_dl_time", 230, "TIME")
    mr.slider_at(t, "fx_dl_fb", 360, "FEEDBACK")
    mr.slider_at(t, "fx_dl_mix", 490, "MIX")
    t.section(592, 1260, "REVERB")
    t.add(kind="keyled", key="fx_rv_on", cx=660, cy=300, w=70, h=70, colour=mr.YELLOW)
    t.label(660, 300 - 35 - 52, "ON", 17)
    mr.rocker_at(t, "fx_rv_type", 780, 300, ["ROOM", "HALL", "PLATE"], 3, name="TYPE", length=150)
    mr.slider_at(t, "fx_rv_size", 940, "SIZE")
    mr.slider_at(t, "fx_rv_decay", 1050, "DECAY")
    mr.slider_at(t, "fx_rv_mix", 1160, "MIX")
    return t


FX_QLINKS = "fx_dl_on,fx_dl_time,fx_dl_fb,fx_dl_mix,fx_rv_on,fx_rv_type,fx_rv_size,fx_rv_decay,fx_rv_mix"
SETTINGS_QLINKS = "oversample,osc_mode,ignore_vel,arp_limit_kbd,mono_retrig"


# ---------------------------------------------------------------- TUI.json / Q-Links.json
def param_table():
    src = open(os.path.join(ROOT, "plugin", "src", "params.inc")).read()
    keys, choices = [], {}
    for m in re.finditer(r'addParam\((choiceParam|floatParam|logParam|boolParam)\("(\w+)", "[^"]*"(?:, \{([^}]*)\})?', src):
        keys.append(m.group(2))
        if m.group(1) == "choiceParam":
            choices[len(keys) - 1] = re.findall(r'"([^"]*)"', m.group(3))
        elif m.group(1) == "boolParam":
            choices[len(keys) - 1] = ["Off", "On"]
    return keys, choices


def bnd(x, y, w, h, focus="No", invalid="Show"):
    return {"version": 1, "acceptsHWFocus": focus, "showWhenDataModelInvalid": invalid, "whenVisible": "Always",
            "boundsType": "Absolute", "bounds": "%d %d %d %d" % (x, y, w, h)}


def comp(name, typ, data, b, remap=None, focus="No", invalid="Show"):
    return {"version": 2, "componentData": {"version": 1, "name": name, "type": typ, "data": data},
            "handle remapping": {"version": 1, "map": remap or []}, "bounds": bnd(*b, focus=focus, invalid=invalid)}


def definition(parts):
    clear = {"version": 1, "focussed": {"version": 1, "colour": "00000000", "image": ""}, "unfocussed": {"version": 1, "colour": "00000000", "image": ""}}
    return {"version": 2, "actions": [{"version": 1, "onAction": "Mouse Down", "handler": "Q-Link", "handleName": "Data", "additionalData": ""}],
            "backgroundData": clear, "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": parts}


def button(name, on, off, bid, n, b):
    return comp(name, "Button", {"version": 2, "onImage": on, "offImage": off, "buttonId": bid, "numButtonsInGroup": n,
                                 "handleName": "Data", "gestureBehaviour": "Instant"}, b)


def parse_layout(lines, art):
    """make_real_skin's layout lines -> control dicts: bounds on the 1280x628 panel, image files in `art`."""
    out, sw = [], {}
    for l in lines:
        t = l.split()[0]
        c = dict(kv.split("=", 1) for kv in shlex.split(l)[1:] if "=" in kv)
        f = lambda k: os.path.join(art, c[k].split("/")[-1])
        if t == "slider_v":
            w, h = int(c["w"]), int(c["h"])
            out.append(dict(kind="film", key=c["key"], bounds=(int(c["cx"]) - w // 2, int(c["cy"]) - h // 2, w, h), strip=f("strip"), frames=int(c["frames"])))
        elif t == "knob":
            s = int(c["bw"])
            out.append(dict(kind="film", key=c["key"], bounds=(int(c["cx"]) - s // 2, int(c["cy"]) - s // 2, s, s), strip=f("strip"), frames=int(c["frames"])))
        elif t == "picture":
            sw[c["key"]] = dict(kind="sw3", key=c["key"], bounds=(int(c["x"]), int(c["y"]), int(c["w"]), int(c["h"])),
                                files=[os.path.join(art, p.split("/")[-1]) for p in c["files"].split(",")])
        elif t in ("enum_v", "enum_h"):
            sw[c["key"]]["dir"] = t[-1]
        elif t in ("toggle", "button"):
            w, h = int(c["w"]), int(c["h"])
            out.append(dict(kind="toggle", key=c["key"], bounds=(int(c["cx"]) - w // 2, int(c["cy"]) - h // 2, w, h), off=f("img"), on=f("img_on")))
    return out + list(sw.values())


def save_png(im, path):
    """256-colour PNG: the strips are many frames of the same panel, a fifth of the size of a true-colour file."""
    im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)


def scaled(path, out, name, frames=1):
    """path's picture (a vertical strip of `frames` frames) shrunk by F into out/name; returns (w, h) of one frame."""
    im = Image.open(path).convert("RGB")
    w, h = im.width, im.height // frames
    nw, nh = sz(w), sz(h)
    res = Image.new("RGB", (nw, nh * frames))
    for i in range(frames):
        res.paste(im.crop((0, i * h, w, (i + 1) * h)).resize((nw, nh), Image.LANCZOS), (0, i * nh))
    save_png(res, os.path.join(out, name))
    return nw, nh


def build_tui(tabs, out, art):
    keys, choices = param_table()
    defs, tabjson = [], []
    for ti, (name, bgfile, ctls, qkeys) in enumerate(tabs):
        parts = []
        for c in ctls:
            idx = keys.index(c["key"])
            x, y, w, h = c["bounds"]
            dname = "c%d_%s_%s" % (ti, c["key"], c.get("i", ""))
            tag = "%d_%s_%s" % (ti, c["key"], c.get("i", ""))
            if c["kind"] == "film":
                nw, nh = scaled(c["strip"], out, "s%s.png" % tag, c["frames"])
                inner = [comp("strip", "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": "s%s.png" % tag, "numFrames": c["frames"],
                                                  "invert": False, "dragOrientation": "Vertical", "handleName": "Data"}, (0, 0, nw, nh))]
            elif c["kind"] == "toggle":
                nw, nh = scaled(c["off"], out, "f%s.png" % tag)
                scaled(c["on"], out, "n%s.png" % tag)
                inner = [button("toggle", "n%s.png" % tag, "f%s.png" % tag, 1, 1, (0, 0, nw, nh))]
            elif c["kind"] == "seg":
                nw, nh = c["bounds"][2], c["bounds"][3]
                inner = [button("seg", c["on"], c["off"], c["i"], c["n"], (0, 0, nw, nh))]
            else:   # sw3: a picture that follows the parameter, three clear touch zones over it
                nw, nh = sz(w), sz(h)
                strip = Image.new("RGB", (nw, nh * 3))
                for i, fpath in enumerate(c["files"]):
                    strip.paste(Image.open(fpath).convert("RGB").resize((nw, nh), Image.LANCZOS), (0, i * nh))
                nm = "p%s.png" % tag
                save_png(strip, os.path.join(out, nm))
                inner = [comp("pic", "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": nm, "numFrames": 3, "handleName": "Data"}, (0, 0, nw, nh))]
                for i in range(3):
                    zb = (0, i * nh // 3, nw, nh // 3) if c.get("dir", "v") == "v" else (i * nw // 3, 0, nw // 3, nh)
                    inner.append(button("z%d" % i, "clear.png", "clear.png", i, 3, zb))
            defs.append({"key": dname, "value": definition(inner)})
            if c["kind"] == "seg":
                bx, by = c["bounds"][0], c["bounds"][1]
            else:
                bx, by = X(x), Y(y)
            parts.append(comp(c["key"], dname, {"version": 1, "handleName": "Data"}, (bx, by, nw, nh),
                              remap=[{"key": "Data", "value": "Parameter %d" % idx}], focus="Yes", invalid="Hide"))
        bgd = {"version": 1, "focussed": {"version": 1, "colour": "ff080808", "image": bgfile}, "unfocussed": {"version": 1, "colour": "ff080808", "image": bgfile}}
        tabjson.append({"version": 1, "tabName": name, "fnKeyIndex": ti, "fnKeySubIndex": 0,
                        "componentDefinition": {"version": 2, "actions": [], "backgroundData": bgd, "ignoreMousePresses": False,
                                                "disableCoarseDataWheel": False, "componentsData": parts},
                        "qlinkBoundsData": []})
    repl = [{"key": "Parameter %d" % i, "value": v} for i, v in sorted(choices.items())]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": defs},
                        "replacementStrings": repl, "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabjson}}
    json.dump(tui, open(os.path.join(out, "TUI.json"), "w"), indent=1)
    qmap = []
    for ti, (name, _, _, qkeys) in enumerate(tabs, 1):
        q = {"Q-Link %d" % (k + 1): (keys.index(qkeys[k]) if k < len(qkeys) and qkeys[k] != "-" else -1) for k in range(16)}
        qmap.append({"Tab": ti, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": q})
    pm = {"Q-Link %d" % (k + 1): k for k in range(16)}
    json.dump({"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
               "Screen Mode Q-Links": {"version": 4, "map": qmap}, "Program Mode Q-Links": pm}, open(os.path.join(out, "Q-Links.json"), "w"), indent=1)


def build(out):
    out = os.path.abspath(out)
    work = os.path.join(out, "..", "skin-work")
    for d in (out, work):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    keys, choices = param_table()
    r = mr.Renderer(work)
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(os.path.join(r.dir, "clear.png"))
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(os.path.join(out, "clear.png"))
    defaults = {}
    panels = [mr.tab_lfo_dco(), mr.tab_filter(), mr.tab_arp(), mr.tab_perform(), tab_fx()]
    tabs, rank = [], {"art": 0, "knob": 1, "slider_v": 2}
    for i, t in enumerate(panels, 1):
        r.save(t.im, "tab%d" % i)
        got = r.tab(i, t)
        r.preview(t, i, defaults)
        q = (mr.QLINKS.get(t.name) or FX_QLINKS).split(",")
        lines = [l for k, l in sorted(got, key=lambda g: rank.get(g[0], 3)) if k != "art"]
        tabs.append((t.name, "tab%d.png" % i, parse_layout(lines, r.dir), q))
    # SETTINGS: make_real_skin's cards (art) with a segment row from the options of each parameter
    t5 = mr.Tab("SETTINGS")
    t5.section(20, 1260, "SETTINGS")
    mr.settings_art(t5)
    r.save(t5.im, "tab6")
    r.preview(t5, 6, defaults)
    seg = []
    for i, (_, key) in enumerate(mr.SETTING_CARDS):
        cx, y = mr.CARD_X[i % 3], mr.CARD_Y[i // 3]
        opts = choices[keys.index(key)]
        sw_, sh_ = 150, 56
        for j, o in enumerate(opts):
            sx, sy = cx - len(opts) * sw_ // 2 + j * sw_, y + 95 - sh_ // 2
            for on in (0, 1):
                seg_img(o, sz(sw_) - 4, sz(sh_), bool(on), fs=17 * F).save(os.path.join(out, "g_%s_%d_%s.png" % (key, j, "on" if on else "off")))
            seg.append(dict(kind="seg", key=key, n=len(opts), i=j, bounds=(X(sx) + 2, Y(sy), sz(sw_) - 4, sz(sh_)),
                            off="g_%s_%d_off.png" % (key, j), on="g_%s_%d_on.png" % (key, j)))
    tabs.append(("SETTINGS", "tab6.png", seg, SETTINGS_QLINKS.split(",")))
    # tab pictures: panel shrunk into the frame (the images the TUI uses and the previews)
    os.makedirs(os.path.join(work, "preview"), exist_ok=True)
    for i in range(1, 7):
        place_tab(Image.open(os.path.join(r.dir, "tab%d.png" % i))).save(os.path.join(out, "tab%d.png" % i))
        place_tab(Image.open(os.path.join(work, "preview_real", "tab%d.png" % i))).save(os.path.join(work, "preview", "tab%d.png" % i))
    build_tui(tabs, out, r.dir)
    print("skin:", len(os.listdir(out)), "files in", out)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "plugin", "skins"))
