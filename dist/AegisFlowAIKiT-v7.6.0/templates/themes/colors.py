"""Verify the actual rounded values that go into the generated files."""
import colorsys
from copy import deepcopy
from templates.themes.presets import THEMES as RAW


def rgb(value):
    if value.startswith("0xFF"):
        return tuple(v / 255 for v in bytes.fromhex(value[4:]))
    h, s, light = map(float, value.replace("%", "").split())
    return colorsys.hls_to_rgb(h / 360, light / 100, s / 100)


def luminance(value):
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb(value)]
    return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))


def contrast(a, b):
    low, high = sorted([luminance(a), luminance(b)])
    return (high + .05) / (low + .05)


def adjusted(background, foreground):
    if contrast(background, foreground) >= 4.5:
        return background
    hue, light, saturation = colorsys.rgb_to_hls(*rgb(background))
    direction = -1 if luminance(foreground) > .18 else 1
    for _ in range(101):
        light = min(1, max(0, light + direction * .01))
        if background.startswith("0x"):
            value = "0xFF" + "".join(f"{round(x * 255):02X}" for x in
                                     colorsys.hls_to_rgb(hue, light, saturation))
        else:
            value = f"{hue * 360:.2f} {saturation * 100:.2f}% {light * 100:.2f}%"
        if contrast(value, foreground) >= 4.5:
            return value
    raise ValueError(f"无法修正主色对比度 {background}")


THEMES = deepcopy(RAW)
for theme in THEMES.values():
    for mode in ("light", "dark"):
        for platform, key in (("web", "primary_fg_"), ("android", "on_primary_")):
            palette = theme[platform]
            palette["primary_" + mode] = adjusted(palette["primary_" + mode], palette[key + mode])

