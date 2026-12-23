#!/usr/bin/env python3
"""Convert gokayfem/glsl-studies (MIT) into Shader Desk shaders.

Usage: python3 -I tools/import_glsl_studies.py CHECKOUT OUT [--full]

Each study is a standalone WebGL2 fragment with its own uniforms. The converter
  * wraps main() in mainImage and maps the public controls to the four knobs. At 0.5, the default,
    every knob leaves the study exactly as published;
  * turns the remaining uniforms into constants with the published defaults, which lets the driver
    fold the diagnostic branches away;
  * renders one sample per pixel where main() averages 2 or 4 subpixel samples (--full keeps them).
    The Pi cannot afford supersampling. Compare both sets before publishing the result.
Showcases (shader-skills, MIT) already use the i* uniforms; those that read a channel are skipped.
The checkout is only read as text, nothing in it is executed."""
import argparse
import re
from pathlib import Path

COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
UNIFORM = re.compile(r"^[ \t]*uniform\s+(?:(?:highp|mediump|lowp)\s+)?(\w+)\s+([^;]+);", re.M)
ZERO = {"float": "0.", "int": "0", "uint": "0u", "bool": "false",
        "vec2": "vec2(0.)", "vec3": "vec3(0.)", "vec4": "vec4(0.)"}
# Names the deck preamble declares. A study using one for its own purpose gets it renamed.
RESERVED = ("hue", "level", "speed", "blackout", "mando1", "mando2", "mando3", "mando4",
            "fragColor", "iMouse", "iBand1", "iOnset1")
REPO = "https://github.com/gokayfem/glsl-studies/blob/main/"
HUE = """vec3 st_hueShift(vec3 c){
    float a=(mando4-.5)*6.2831853;
    const vec3 k=vec3(.57735027);
    return c*cos(a)+cross(k,c)*sin(a)+k*dot(k,c)*(1.-cos(a));
}
"""


def close(text, start, pair="{}"):
    """Index just after the bracket that closes text[start]."""
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == pair[0]) - (text[i] == pair[1])
        if not depth:
            return i + 1
    raise ValueError("unbalanced brackets")


def single_sample(main):
    """Drop the subpixel average of main(). Returns (text, changed)."""
    changed = False
    pos = 0
    loop = re.compile(r"for\s*\(\s*int\s+(\w+)\s*=\s*0\s*;\s*\1\s*<\s*([24])\s*;\s*(?:\+\+\s*\1|\1\s*\+\+)\s*\)\s*")
    while m := loop.search(main, pos):
        end = close(main, m.end()) if main[m.end()] == "{" else main.index(";", m.end()) + 1
        body = main[m.end():end]
        sums = re.findall(r"(?<![\w.])(\w+)\s*\+=", body)
        if len(sums) != 1 or "gl_FragCoord" not in body:
            pos = end
            continue
        head = m.group(0).replace("<" + m.group(2), "<1").replace("< " + m.group(2), "< 1")
        new = f"{head}{body}\n    {sums[0]}*={m.group(2)}.;"
        main = main[:m.start()] + new + main[end:]
        pos = m.start() + len(new)
        changed = True
    # .5*(render(a)+render(b))
    for m in reversed(list(re.finditer(r"0?\.50?\s*\*\s*\(", main))):
        end = close(main, m.end() - 1, "()")
        inner = main[m.end():end - 1]
        call = re.match(r"\s*(\w+)\s*\(", inner)
        if not call or call.group(1) in ("vec2", "vec3", "vec4"):
            continue
        first = close(inner, call.end() - 1, "()")
        rest = re.fullmatch(r"\s*\+\s*" + call.group(1) + r"\s*(\(.*\))\s*", inner[first:], re.S)
        if rest and close(rest.group(1), 0, "()") == len(rest.group(1)):
            main = main[:m.start()] + "(" + inner[:first] + ")" + main[end:]
            changed = True
    return main, changed


def camera_defaults(root):
    """Published camera and light of fibres 01-10, which have no built-in hero view."""
    table = {}
    vec = lambda s: "vec3(%s)" % ",".join(repr(float(v)) for v in s.strip(" ()").split(","))
    for line in (root / "fibres/README.md").read_text().splitlines():
        cells = line.replace("\u2212", "-").split("|")
        if re.match(r"\| \d\d ", line) and "(" in line and len(cells) == 7:
            table[line[2:4]] = {"uCamPos": vec(cells[2]), "uCamTarget": vec(cells[3]),
                                "uCamFov": repr(float(cells[4])), "uLightMask": "7",
                                "uInternalLight": repr(float(cells[5].split("/")[0]))}
    return table


def header(title, author, url, knobs):
    lines = [f"// {title}", f"// Copied from {url}", f"// Autor: {author}", "// Licencia: MIT", f"// Título: {title}"]
    return "\n".join(lines + [f"// Mando: {n} = {label}" for n, label in knobs]) + "\n"


def rename_reserved(text, names=RESERVED):
    for name in names:
        text = re.sub(rf"\b{name}\b", "st_" + name, text)   # struct fields too
    return text


def convert_study(text, title, url, values, full=False):
    text = re.sub(r"^#version[^\n]*\n", "", text)
    out = re.search(r"^[ \t]*out\s+vec4\s+(\w+)\s*;", text, re.M)
    text = text.replace(out.group(0), "vec4 st_out;", 1)
    text = re.sub(rf"(?<![\w.]){out.group(1)}\b", "st_out", text)
    text = rename_reserved(text)
    used = set(re.findall(r"\bu[A-Z]\w*", COMMENTS.sub(" ", UNIFORM.sub("", text))))
    live, setup = [], []

    def declare(m):
        kind, names = m.groups()
        rows = []
        if full:   # clips need the published three-second loop
            values["uLoop"] = {"int": "1", "float": "1."}.get(kind, "true")
        for name in (n.strip() for n in names.split(",")):
            if name not in used:
                continue
            if name == "uResolution":
                rows.append("#define uResolution (iResolution.xy)")
            elif name == "uTime":
                rows.append("#define uTime iTime")
            elif name in ("uOpen", "uCamMode", "uLightMode") and name not in live:
                live.append(name)
                rows.append(f"{kind} {name};")
            elif kind == "sampler2D":
                rows.append(f"// {name}: no receiver texture on the desk")
            else:
                rows.append(f"const {kind} {name}={values.get(name, ZERO[kind])};")
        return "\n".join(rows)

    text = UNIFORM.sub(declare, text)
    if re.search(r"\btexture\s*\(|\btextureLod\s*\(|\btexelFetch\s*\(", COMMENTS.sub(" ", text)):
        text = re.sub(r"\b(?:texture|texelFetch|textureLod)\s*\(\s*uReceiver\b", "st_none(uReceiver", text)
        text = re.sub(r"st_none\(uReceiver\s*,", "st_none(", text)
        text = "vec4 st_none(vec2 p){return vec4(0.);}\nvec4 st_none(vec2 p,float l){return vec4(0.);}\n" \
               "vec4 st_none(ivec2 p,int l){return vec4(0.);}\n" + text
        text = re.sub(r"\btextureSize\s*\(\s*uReceiver\s*,\s*0\s*\)", "ivec2(1)", text)
    m = re.search(r"\bvoid\s+main\s*\(\s*(?:void)?\s*\)\s*\{", text)
    end = close(text, m.end() - 1)
    main, lite = text[m.start():end], False
    if not full:
        main, lite = single_sample(main)
    main = re.sub(r"\bmain\s*\(\s*(?:void)?\s*\)", "st_main()", main, count=1)
    text = text[:m.start()] + main + text[end:]
    knobs = []
    if "uOpen" in live:
        knobs.append((1, "Open / alternate state"))
        kind = "int(step(.75,mando1))" if re.search(r"^int uOpen;", text, re.M) else "clamp(mando1*2.-1.,0.,1.)"
        setup.append(f"uOpen={kind};")
    if "uCamMode" in live:
        knobs.append((2, "Close-up camera"))
        setup.append("uCamMode=mando2>.75?1:0;")
    if "uLightMode" in live:
        knobs.append((3, "Light: back/side/main/bw"))
        setup.append("uLightMode=mando3<.2?3:mando3<.4?2:mando3>.8?1:0;")
    knobs.append((4, "Hue shift"))
    text = header(title, "Gökay Aydoğan", url, knobs) + text.rstrip() + "\n" + HUE
    return text + ("void mainImage(out vec4 color,in vec2 coord){\n    " + "\n    ".join(setup + [
        "st_main();", "color=vec4(clamp(st_hueShift(st_out.rgb),0.,1.),1.);"]) + "\n}\n"), lite


def convert_showcase(text, title, url, full=False):
    if not full:
        text = re.sub(r"(\bconst int (?:SAMPLES|AA)\s*=\s*|^#define (?:SAMPLES|AA) +)\d+", r"\g<1>1", text, flags=re.M)
    code = COMMENTS.sub(" ", text)
    if re.search(r"\biChannel[0-3]\b", UNIFORM.sub("", code)) or "mainImage" not in code:
        return None
    text = re.sub(r"^#version[^\n]*\n", "", text)
    text = UNIFORM.sub("", text)
    text = re.sub(r"^\s*out\s+vec4\s+\w+\s*;", "", text, flags=re.M)
    m = re.search(r"\bvoid\s+main\s*\(\s*(?:void)?\s*\)\s*\{", text)
    text = text[:m.start()] + text[close(text, m.end() - 1):]
    body = COMMENTS.sub(" ", text)
    if re.search(r"\b(iDate|iTimeDelta|iFrameRate|iChannelTime|iChannelResolution)\b", body):
        return None
    text = rename_reserved(text, tuple(n for n in RESERVED if n not in ("fragColor", "iMouse")))
    text = re.sub(r"\bmainImage\b", "st_image", text)
    return (header(title, "Gökay Aydoğan", url, [(4, "Hue shift")]) + re.sub(r"\n{3,}", "\n\n", text).strip() + "\n" + HUE +
            "void mainImage(out vec4 color,in vec2 coord){\n    vec4 c=vec4(0.);\n    st_image(c,coord);\n"
            "    color=vec4(clamp(st_hueShift(c.rgb),0.,1.),1.);\n}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--full", action="store_true", help="keep the subpixel samples and the three-second loop, for render_loop_clips.py")
    args = parser.parse_args()
    root = args.checkout
    args.out.mkdir(parents=True, exist_ok=True)
    cameras = camera_defaults(root)
    titles = {}
    for page in root.glob("*/*.md"):
        for label, dest in re.findall(r"\[([^\[\]\n]+)\]\(((?:lib|animated)/\d\d_\w+\.glsl)\)", page.read_text()):
            titles[f"{page.parent.name}/{Path(dest).stem}"] = label
    counts = {"studies": 0, "single_sample": 0, "showcases": 0, "skipped": 0}
    for path in sorted([*root.glob("*/lib/*.glsl"), *root.glob("*/animated/*.glsl")]):
        text = path.read_text()
        if not text.startswith("#version"):
            continue
        group, stem = path.parent.parent.name, path.stem
        values = {"uBgColor": "vec3(-1.)"} if group == "fur" else {}
        if group == "fibres":
            values.update(cameras.get(stem[:2], {}))
        result, lite = convert_study(text, titles.get(f"{group}/{stem}", stem[3:].replace("_", " ").capitalize()),
                                     REPO + path.relative_to(root).as_posix(), values, args.full)
        name = f"gs_{group}_{stem}".lower()[:60].rstrip("_")
        (args.out / f"{name}.glsl").write_text(result)
        counts["studies"] += 1
        counts["single_sample"] += lite
    for path in sorted(root.glob("showcases/*/*.glsl")):
        m = re.fullmatch(r"fn-(\d+)-(.+)", path.stem)
        words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", m.group(2)) if m else path.stem
        result = convert_showcase(path.read_text(), words[:1].upper() + words[1:],
                                  REPO + path.relative_to(root).as_posix(), args.full)
        if result is None:
            counts["skipped"] += 1
            continue
        name = re.sub(r"[^a-z0-9]+", "_", f"gx_{m.group(1) if m else ''}_{words}".lower())[:60].strip("_")
        (args.out / f"{name}.glsl").write_text(result)
        counts["showcases"] += 1
    print(counts)


if __name__ == "__main__":
    main()
