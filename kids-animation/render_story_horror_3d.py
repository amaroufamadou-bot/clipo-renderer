#!/usr/bin/env python3
"""Cinematic horror-adventure skin for the existing Léo & Mia Blender renderer.

Run:
  blender -b -P kids-animation/render_story_horror_3d.py -- story.json --output horror.mp4
The existing character rigs and animation system remain the source of truth.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import render_story_3d as base

_original_material = base.material
_original_setup_scene = base.setup_scene


def horror_material(name, color, roughness=0.78):
    # Re-grade the existing environments without changing Léo or Mia's fur colours.
    palette = {
        "MeadowGround": (0.035, 0.075, 0.105),
        "HillGreen": (0.055, 0.105, 0.16),
        "SkyBlue": (0.018, 0.035, 0.075),
        "SunGold": (0.66, 0.78, 0.98),  # existing sun prop becomes a cold moon
        "SceneTrunk": (0.055, 0.045, 0.075),
        "SceneLeaves": (0.045, 0.095, 0.13),
        "CaptionWhite": (0.78, 0.88, 1.0),
        "TitleNavy": (0.82, 0.86, 0.94),
    }
    if name.startswith("StoryBall_"):
        color = (0.12, 0.075, 0.19)  # ominous floating relic instead of a bright toy
    elif name.startswith("SceneAccent_"):
        color = (0.34, 0.16, 0.30)
    else:
        for key, replacement in palette.items():
            if name.startswith(key):
                color = replacement
                break
    return _original_material(name, color, roughness)


def horror_setup_scene(width, height, fps, total_frames):
    scene = _original_setup_scene(width, height, fps, total_frames)
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.018, 0.028, 0.065, 1.0)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.42
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "paint.sl"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.view_settings.exposure = 0.25  # retain detail; never crush the image to black
    scene.view_settings.gamma = 1.08
    return scene


def horror_environment(setting, index, start, end):
    mat = base.material
    vis = base.key_visibility
    sph = base.sphere
    cyl = base.cylinder_between
    bark = mat("HorrorBark_%d" % index, (0.055, 0.045, 0.07))
    stone = mat("HorrorStone_%d" % index, (0.13, 0.16, 0.23))
    cold = mat("HorrorColdLight_%d" % index, (0.55, 0.68, 0.95), 0.25)
    amber = mat("HorrorLantern_%d" % index, (0.95, 0.40, 0.10), 0.35)
    shadow = mat("HorrorShadow_%d" % index, (0.012, 0.016, 0.03))
    setting = (setting or "haunted_forest").lower()

    if setting in ("haunted_forest", "foggy_forest", "dead_wood"):
        for side in (-1, 1):
            for j in range(2):
                x = side * (2.9 + j * 0.55)
                trunk = cyl("HorrorTreeTrunk_%d_%d_%d" % (index, side, j),
                            (x, 2.4, 0.0), (x + side * 0.22, 2.4, 4.0 - j * 0.35), 0.16, bark)
                vis(trunk, start, end)
                branch = cyl("HorrorTreeBranch_%d_%d_%d" % (index, side, j),
                             (x + side * 0.08, 2.4, 2.3), (x - side * 0.72, 2.4, 3.0), 0.085, bark)
                vis(branch, start, end)
    elif setting in ("abandoned_house", "hallway", "attic", "basement"):
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 3.15, 2.1, 2.0))
            wall = bpy.context.object
            wall.name = "HorrorWall_%d_%d" % (index, side)
            wall.scale = (0.42, 0.5, 2.4)
            wall.data.materials.append(stone)
            vis(wall, start, end)
        # A dark doorway gives the camera a readable focal point.
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.0, 1.25))
        door = bpy.context.object
        door.name = "HorrorDoorway_%d" % index
        door.scale = (0.95, 0.18, 1.5)
        door.data.materials.append(shadow)
        vis(door, start, end)
        lantern = sph("HorrorLantern_%d" % index, (1.45, 1.55, 2.45), (0.16, 0.16, 0.23), amber)
        vis(lantern, start, end)
    elif setting in ("graveyard", "old_cemetery"):
        for j in range(5):
            x = -2.7 + j * 1.35
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 2.25, 0.42))
            grave = bpy.context.object
            grave.name = "HorrorGravestone_%d_%d" % (index, j)
            grave.scale = (0.48, 0.18, 0.78)
            grave.data.materials.append(stone)
            vis(grave, start, end)
    elif setting in ("cave", "underground_tunnel"):
        for side in (-1, 1):
            for j in range(3):
                rock = sph("HorrorCaveRock_%d_%d_%d" % (index, side, j),
                           (side * (2.6 + j * 0.15), 2.7, 0.65 + j * 0.85),
                           (0.85, 0.65, 0.72), stone)
                vis(rock, start, end)

    # A distant, ambiguous silhouette appears only in selected scenes.
    if setting in ("haunted_forest", "abandoned_house", "graveyard", "mirror_room"):
        figure = sph("DistantShadow_%d" % index, (1.95, 3.0, 2.25), (0.36, 0.22, 1.15), shadow)
        vis(figure, start, end)
        head = sph("DistantShadowHead_%d" % index, (1.95, 3.0, 3.52), (0.34, 0.22, 0.34), shadow)
        vis(head, start, end)
    # A small practical light anchors the eye and prevents muddy, unreadable frames.
    glow = sph("PracticalAmber_%d" % index, (-2.25, 1.45, 1.9), (0.12, 0.12, 0.18), amber)
    vis(glow, start, end)


# Patch the existing renderer's extension points. Character meshes, identity,
# animation curves, scene timing and MP4 encoding remain the existing engine.
base.material = horror_material
base.setup_scene = horror_setup_scene
base.add_scene_environment = horror_environment

if __name__ == "__main__":
    base.main()
