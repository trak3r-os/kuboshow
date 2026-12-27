"""Save projector calibration and apply contours to the matching show zones."""

import copy
import unicodedata

from model import _validate_outputs


CALIBRATION = frozenset({
    "region", "crop", "blend", "blendGamma", "blendPower", "gamma", "gammaRGB",
    "blackLevel", "brightness", "corners", "warp",
})


def _zone_name(zone):
    return unicodedata.normalize("NFC", zone["name"]).casefold()


def _matching_zones(zones, output_index, requested=None):
    found = {}
    for index, zone in enumerate(zones):
        key = _zone_name(zone)
        if requested is not None and key not in requested:
            continue
        if key in found:
            raise ValueError(f'Output {output_index + 1} has multiple zones named "{zone["name"]}". Rename them before using the mapping.')
        found[key] = index
    return found


def capture_mapping(outputs):
    """Return only the calibration, named contours, and mask roles."""
    mapping = []
    for index, output in enumerate(_validate_outputs(outputs)):
        zones = output.get("zones", [])
        _matching_zones(zones, index)
        layout = {key: value for key, value in output.items() if key in CALIBRATION or key == "name"}
        layout["zones"] = [
            {"name": zone["name"], "points": zone["points"],
             "mode": "mask" if zone["mode"] == "mask" else "scene",
             **({"enabled": zone["enabled"]} if zone["mode"] == "mask" else {})}
            for zone in zones
        ]
        mapping.append(layout)
    return mapping


def _whole_picture(zone):
    return sorted(map(tuple, zone["points"])) == [(0, 0), (0, 1), (1, 0), (1, 1)]


def apply_mapping(outputs, mapping, enable=False):
    """Update existing contours by name without moving the show's zone order.

    Surfaces the show does not have start switched off, so a template from another venue cannot paint over a show
    that is ready. ``enable`` is for "project on these shapes" (Create event, a saved facade): they start on; a
    full-picture background goes under the zones the show already has, and if none of those was lit, every
    matched one is switched on too, so that the wall is not left black.
    """
    result = copy.deepcopy(outputs)
    kept = sum(len(output.get("zones", [])) for output in outputs[len(mapping):])
    summary = {"outputs": len(mapping), "matched": 0, "added": 0, "kept": kept}
    for output_index, layout in enumerate(mapping):
        existing = output_index < len(result)
        current = result[output_index] if existing else {"name": layout["name"]}
        zones = current.get("zones", [])
        contours = layout["zones"]
        requested = {_zone_name(contour) for contour in contours}
        dark = not any(zone.get("enabled", True) and zone["mode"] != "mask" for zone in zones)
        under = 0                                       # backgrounds added below the show's own zones
        matches = _matching_zones(zones, output_index, requested)
        summary["kept"] += len(zones) - len(matches)
        for contour in contours:
            key = _zone_name(contour)
            if key in matches:
                zone = zones[matches[key] + under]
                zone["points"] = contour["points"]
                if enable and dark and zone["mode"] != "mask":
                    zone["enabled"] = True
                summary["matched"] += 1
            else:
                added = dict(contour, enabled=contour.get("enabled", enable))
                if enable and _whole_picture(added):
                    zones.insert(under, added)
                    under += 1
                else:
                    zones.append(added)
                summary["added"] += 1
        updated = {key: value for key, value in current.items() if key not in CALIBRATION}
        updated.update((key, value) for key, value in layout.items() if key in CALIBRATION)
        updated["zones"] = zones
        if existing:
            result[output_index] = updated
        else:
            result.append(updated)
    return _validate_outputs(result), summary
