"""Synchronize the two offline asset bundles. Run after changing provider or format art."""

import argparse
import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

APP = Path(__file__).resolve().parent / "Row9App" / "Assets.xcassets"
WEB = APP.parents[3] / "frontend" / "src" / "assets"
SVG = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", SVG[1:-1])


def standalone(data):
    # The asset compiler silently drops nested SVG <use> elements, including the
    # lettering after "4K". Expand references while keeping vector paths intact.
    if b"<use" not in data:
        return data
    root = ET.fromstring(data)
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}

    def expand(element):
        if element.tag == SVG + "use":
            ref = copy.deepcopy(ids[element.attrib["href"][1:]])
            x, y = element.get("x", "0"), element.get("y", "0")
            element.clear()
            element.tag = SVG + "g"
            element.set("transform", f"translate({x} {y})")
            element.append(ref)
        element.attrib.pop("id", None)
        for child in list(element):
            if child.tag == SVG + "defs":
                element.remove(child)
            else:
                expand(child)

    expand(root)
    return ET.tostring(root, encoding="utf-8") + b"\n"


def outputs():
    for svg in sorted(APP.glob("rating-*.imageset/*.svg")):
        yield WEB / "providers" / svg.name.removeprefix("rating-"), svg.read_bytes()
    yield WEB / "providers/jellyfin.png", (APP / "jellyfin-logo.imageset/jellyfin-logo.png").read_bytes()
    images = {"mark-emby": WEB / "providers/emby.svg"}
    images.update({"format-" + f.stem: f for f in sorted((WEB / "formats").glob("*.svg"))})
    for name, svg in images.items():
        folder = APP / (name + ".imageset")
        yield folder / (name + ".svg"), standalone(svg.read_bytes())
        catalog = {
            "images": [{"filename": name + ".svg", "idiom": "universal"}],
            "info": {"author": "xcode", "version": 1},
            "properties": {"preserves-vector-representation": True, "template-rendering-intent": "template"},
        }
        yield folder / "Contents.json", (json.dumps(catalog, indent=2) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for target, content in outputs():
        if target.exists() and target.read_bytes() == content:
            continue
        if args.check:
            raise SystemExit(f"Out of sync: {target.name}. Run python3 ios/Row9/sync_marks.py")
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
