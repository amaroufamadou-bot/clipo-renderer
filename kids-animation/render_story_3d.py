#!/usr/bin/env python3
"""Blender-based stylized 3D renderer for preschool story JSON files.

Run with:
  blender -b -P render_story_3d.py -- story.json --output story-3d.mp4
This file is executed by Blender's bundled Python interpreter.
"""
import argparse
import json
import math
import sys
from pathlib import Path

# Blender's embedded Python may omit the -P script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from story_validation import validate_story

import bpy
from mathutils import Vector

W, H = 720, 1280
FPS = 24


def material(name, color, roughness=0.78):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.075
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.18
    return mat


def sphere(name, location, scale, mat, parent=None):
    # Adaptive polygon budget: large character forms keep enough curvature;
    # small facial details and props use far fewer CPU-rendered polygons.
    largest = max(abs(float(v)) for v in scale)
    segments, rings = (48, 32) if largest >= 0.45 else (32, 20) if largest >= 0.16 else (24, 16)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    # The 48x32 UV mesh is already smooth; avoid per-frame subdivision
    # on the CPU-only GitHub runner.
    if parent:
        obj.parent = parent
        obj.location = location
    return obj


def cylinder_between(name, a, b, radius, mat, parent=None):
    a, b = Vector(a), Vector(b)
    direction = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=direction.length,
                                        location=(a + b) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction.to_track_quat("Z", "Y")
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def key_visibility(obj, start, end):
    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=max(1, start - 1))
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=start)
    obj.keyframe_insert(data_path="hide_render", frame=end)
    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=end + 1)


def look_at(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_character(actor, index, start, end, fps, scene_action="idle", dialogue_events=(), root_x=None):
    name = actor.get("name", "Ami")
    animal = actor.get("animal", "rabbit")
    hex_color = actor.get("color", "#E9A23B").lstrip("#")
    color = tuple(int(hex_color[i:i+2], 16) / 255 for i in (0, 2, 4))
    fur = material("Fur_" + name, color)
    dark = material("Outline_" + name, (0.20, 0.13, 0.10))
    cream = material("Muzzle_" + name, (1.0, 0.82, 0.68))
    white = material("EyeWhite_" + name, (1.0, 1.0, 1.0))
    black = material("Eye_" + name, (0.035, 0.03, 0.04))
    root = bpy.data.objects.new("Actor_" + name, None)
    bpy.context.collection.objects.link(root)
    root.location = (float(root_x) if root_x is not None else float(actor.get("x", 0.5)) * 4 - 2, 0, 1.65)
    parts = []
    arms, legs, mouths, brows, ears = [], [], [], [], []
    parts.append(sphere(name+"_body", (0, 0, 0), (0.66, 0.46, 0.86), fur, root))
    head = sphere(name+"_head", (0, -0.02, 1.12), (0.86, 0.66, 0.80), fur, root)
    parts.append(head)
    # A softly shaded chest patch and short neck give the characters a more
    # natural, upright, storybook-animal silhouette without changing their identity.
    parts.append(sphere(name+"_neck", (0, -0.015, 0.72), (0.38,0.39,0.36), fur, root))
    parts.append(sphere(name+"_chest", (0, -0.435, -0.18), (0.39,0.075,0.48), cream, root))
    eye_whites, pupils = [], []
    tail = None
    if animal == "lion":
        mane = material("Mane_" + name, (0.72, 0.40, 0.15))
        parts.append(sphere(name+"_mane", (0, 0.08, 1.10), (0.94, 0.72, 0.84), mane, root))
        # Soft rounded mane tufts make the lion silhouette more recognisable.
        for tuft_index in range(10):
            angle = (2 * math.pi * tuft_index) / 10
            tuft = sphere(name+"_mane_tuft_"+str(tuft_index),
                          (math.cos(angle)*0.82, 0.10, 1.10+math.sin(angle)*0.78),
                          (0.22,0.24,0.24), mane, root)
            parts.append(tuft)
        parts.append(sphere(name+"_face", (0, -0.48, 1.12), (0.62, 0.28, 0.58), fur, root))
        tail = sphere(name+"_tail", (0.0, 0.48, -0.48), (0.20,0.22,0.24), cream, root)
        parts.append(tail)
        for side in (-1, 1):
            parts.append(sphere(name+"_ear", (side*0.57, -0.02, 1.66), (0.22,0.18,0.25), fur, root))
    else:
        inner_ear = material("InnerEar_" + name, (0.92,0.48,0.60))
        for side in (-1, 1):
            ear = sphere(name+"_ear", (side*0.34, 0.0, 1.82), (0.20,0.18,0.58), fur, root)
            ear.rotation_euler[1] = side * -0.18
            parts.append(ear)
            ears.append((side, ear))
            inner = sphere(name+"_inner_ear", (side*0.34, -0.165, 1.82),
                           (0.105,0.045,0.40), inner_ear, root)
            inner.rotation_euler[1] = side * -0.18
            parts.append(inner)
    brow_mat = material("Brow_" + name, (0.48,0.30,0.24))
    blush = material("CheekBlush_" + name, (1.0,0.60,0.62), 0.92)
    eye_glint = material("EyeGlint_" + name, (1.0,1.0,1.0), 0.18)
    for side in (-1, 1):
        eye_white = sphere(name+"_eye_white", (side*0.29, -0.625, 1.29), (0.18,0.085,0.22), white, root)
        pupil = sphere(name+"_pupil", (side*0.29, -0.704, 1.29), (0.102,0.052,0.145), black, root)
        eye_whites.append(eye_white)
        pupils.append(pupil)
        parts.extend((eye_white, pupil))
        # Warm iris rings and layered catchlights give the eyes more depth and expression.
        iris_mat = material("Iris_" + name, (0.30, 0.16, 0.09), 0.28)
        parts.append(sphere(name+"_iris", (side*0.29, -0.735, 1.29), (0.073,0.028,0.105), iris_mat, root))
        parts.append(sphere(name+"_eye_glint", (side*0.255, -0.765, 1.355), (0.048,0.018,0.055), eye_glint, root))
        parts.append(sphere(name+"_eye_glint_small", (side*0.325, -0.765, 1.265), (0.020,0.012,0.023), eye_glint, root))
        parts.append(sphere(name+"_cheek", (side*0.48, -0.655, 1.02), (0.16,0.045,0.095), blush, root))
        brow = sphere(name+"_eyebrow", (side*0.29, -0.645, 1.57), (0.125,0.035,0.025), brow_mat, root)
        brow.rotation_euler[1] = side * -0.12
        parts.append(brow)
        brows.append((side, brow))
        arm = sphere(name+"_arm", (side*0.69, -0.02, 0.28), (0.19,0.19,0.46), fur, root)
        # Small articulated palms and fingers make gestures read as deliberate actions.
        hand = sphere(name+"_hand", (side*0.82, -0.035, -0.20), (0.17,0.15,0.16), fur, arm)
        parts.append(hand)
        for finger_index in range(3):
            finger_x = (finger_index - 1) * 0.085
            finger = sphere(name+"_finger_"+str(side)+"_"+str(finger_index),
                            (finger_x, -0.035, -0.075), (0.052,0.060,0.095), fur, hand)
            parts.append(finger)
        leg = sphere(name+"_leg", (side*0.32, 0.0, -0.78), (0.22,0.23,0.38), fur, root)
        foot = sphere(name+"_foot", (side*0.32, -0.16, -1.02), (0.25,0.34,0.16), cream, root)
        arms.append((side, arm))
        legs.append((side, leg))
        parts.extend((arm, leg, foot))
    parts.append(sphere(name+"_muzzle", (0,-0.735,0.98), (0.34,0.13,0.21), cream, root))
    nose_mat = material("Nose_" + name, (0.48,0.29,0.29), 0.55)
    parts.append(sphere(name+"_nose", (0,-0.855,1.105), (0.085,0.055,0.060), nose_mat, root))
    mouth = sphere(name+"_mouth", (0,-0.855,0.875), (0.105,0.035,0.035), dark, root)
    parts.append(mouth)
    mouths.append(mouth)
    action = actor.get("action", scene_action)
    emotion = actor.get("emotion", "happy")
    speed = max(0.2, float(actor.get("speed", 1.0)))
    start_x = float(root_x) if root_x is not None else float(actor.get("x", 0.5)) * 4 - 2
    walk_distance = float(actor.get("walk_distance", 0.9 if action == "walk" else 1.5))
    walk_direction = -1.0 if actor.get("walk_direction") == "left" else 1.0
    root.keyframe_insert(data_path="location", frame=start)
    root.keyframe_insert(data_path="rotation_euler", frame=start)
    # Smooth gait cycle: alternating legs/arms, vertical body bounce and real
    # forward displacement. Walk loops are bounded to keep the actor in frame.
    key_step = max(1, round(fps / 3))
    # Animate the head independently so the characters look around and react,
    # rather than behaving like a single rigid toy.
    head.keyframe_insert(data_path="rotation_euler", frame=start)
    for frame in range(start, end + 1, key_step):
        progress = (frame-start) / max(1, end-start)
        phase = (frame-start) / fps * (9.0 if action in ("run","dance") else 6.2) * speed
        bob = math.sin(phase * 2.0) * (0.13 if action in ("walk","run") else 0.20 if action=="dance" else 0.045)
        if action == "jump":
            bob += abs(math.sin((frame-start)/fps*2.1))*0.55
        root.location.z = 1.65 + bob
        if action in ("walk", "run"):
            stride = walk_distance if action == "walk" else walk_distance * 1.7
            root.location.x = start_x + walk_direction * stride * progress
            root.rotation_euler[1] = walk_direction * 0.025
        if action == "dance":
            root.rotation_euler[1] = math.sin(phase)*0.16
        elif action == "wave":
            root.rotation_euler[1] = math.sin(phase*1.6)*0.035
        root.keyframe_insert(data_path="location", frame=frame)
        root.keyframe_insert(data_path="rotation_euler", frame=frame)
        head.rotation_euler[1] = 0.055 * math.sin(phase * 0.72) + (0.07 if emotion == "curious" else 0.0)
        head.rotation_euler[0] = 0.035 * math.sin(phase * 0.48)
        head.keyframe_insert(data_path="rotation_euler", frame=frame)
        # Eye direction follows the current action and gives the face intent.
        look_phase = math.sin(phase * 0.38)
        for side, pupil in zip((-1, 1), pupils):
            pupil.location.x = side * 0.29 + look_phase * 0.035
            pupil.keyframe_insert(data_path="location", frame=frame)
        # A soft, periodic blink keeps the expression from feeling frozen.
        if (frame - start) % max(1, fps * 4) < key_step:
            for eye in eye_whites + pupils:
                eye.scale.z = 0.018
                eye.keyframe_insert(data_path="scale", frame=frame)
                eye.scale.z = 0.22 if eye in eye_whites else 0.145
                eye.keyframe_insert(data_path="scale", frame=min(end, frame + 2))
        if tail is not None:
            tail.rotation_euler[1] = math.sin(phase * 1.2) * 0.32
            tail.keyframe_insert(data_path="rotation_euler", frame=frame)
        brow_lift = {"happy":0.025, "curious":0.055, "worried":-0.015, "thoughtful":0.025, "excited":0.065, "calm":0.0}.get(emotion, 0.0)
        for side, brow in brows:
            brow.location.z = 1.52 + brow_lift
            brow.rotation_euler[1] = side * (-0.12 + (0.10 if emotion == "curious" and side == 1 else 0.0))
            brow.keyframe_insert(data_path="location", frame=frame)
            brow.keyframe_insert(data_path="rotation_euler", frame=frame)
        for side, ear in ears:
            ear_tilt = 0.0 if emotion in ("calm", "happy") else 0.12 if emotion in ("curious", "excited") else -0.10
            ear.rotation_euler[1] = side * (-0.18 + ear_tilt + (0.06 * math.sin(phase) if action in ("jump","dance") else 0.0))
            ear.keyframe_insert(data_path="rotation_euler", frame=frame)
        for side, arm in arms:
            if action == "wave" and side == 1:
                arm.rotation_euler[1] = 0.95 + abs(math.sin(phase*1.8))*0.38
            elif action in ("walk", "run", "dance"):
                arm.rotation_euler[1] = side * math.sin(phase) * 0.58
            else:
                arm.rotation_euler[1] = side * 0.08 * math.sin(phase)
            arm.keyframe_insert(data_path="rotation_euler", frame=frame)
        for side, leg in legs:
            leg.rotation_euler[0] = side * math.sin(phase) * (0.42 if action in ("walk","run","dance") else 0.04)
            leg.keyframe_insert(data_path="rotation_euler", frame=frame)
    # Key only speech intervals, not every rendered frame. The old per-frame
    # loop created thousands of redundant F-curves and slowed scene construction.
    for event in dialogue_events:
        if event.get("speaker") != name:
            continue
        speech_start = max(start, int(float(event.get("start_seconds", 0)) * fps) + 1)
        speech_end = min(end, int(float(event.get("end_seconds", 0)) * fps) + 1)
        if speech_end <= speech_start:
            continue
        for frame in range(speech_start - 2, speech_end + 3, 3):
            frame = max(start, min(end, frame))
            seconds = (frame - 1) / fps
            local_t = max(0.0, (frame - speech_start) / fps)
            # Speaker-locked syllabic rhythm; this is approximate speech sync,
            # not phoneme-level lip synchronization.
            pulse = abs(math.sin(local_t * 2.0 * math.pi * 4.4)) > 0.42
            for mouth in mouths:
                mouth.scale.z = 0.035 + (0.105 if pulse else 0.0)
                mouth.scale.x = 0.105 + (0.025 if pulse else 0.0)
                mouth.keyframe_insert(data_path="scale", frame=frame)
    for mouth in mouths:
        mouth.scale.z = 0.035
        mouth.keyframe_insert(data_path="scale", frame=end)
    # Ease every keyed character motion so gestures flow between poses.
    for obj in [root, head, *[a for _, a in arms], *[leg for _, leg in legs], *eye_whites, *pupils, *[b for _, b in brows], *[ear for _, ear in ears]]:
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "BEZIER"
    key_visibility(root, start, end)
    for part in parts:
        key_visibility(part, start, end)
    return root


def add_text(body, name, location, size, mat, start, end):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.size = size
    curve.align_x = "CENTER"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.pi/2, 0, 0)
    obj.data.materials.append(mat)
    key_visibility(obj, start, end)
    return obj


def setup_scene(width, height, fps, total_frames):
    # Remove Blender's startup objects (especially the default white cube),
    # which otherwise remain in every render and obscure the characters.
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    # CPU-friendly stylized 3D rendering. Workbench keeps material colors,
    # smooth geometry, studio shading, shadows and cavity while avoiding
    # the extremely slow software-EGL EEVEE path on free hosted runners.
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.studio_light = "paint.sl"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.show_cavity = True
    shading.cavity_type = "WORLD"
    shading.curvature_ridge_factor = 1.15
    shading.curvature_valley_factor = 0.8
    shading.show_specular_highlight = True
    shading.background_type = "WORLD"
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.world.use_nodes = True
    world_bg = scene.world.node_tree.nodes.get("Background")
    if world_bg:
        world_bg.inputs["Color"].default_value = (0.42, 0.72, 0.88, 1.0)
        world_bg.inputs["Strength"].default_value = 0.8
    bpy.ops.object.camera_add(location=(0, -17, 7.2))
    camera = bpy.context.object
    camera.name = "StoryCamera"
    look_at(camera, (0, 0, 2.4))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 8.8
    scene.camera = camera
    bpy.ops.object.light_add(type="AREA", location=(-5, -8, 10))
    key = bpy.context.object
    key.data.energy = 1500
    key.data.shape = "DISK"
    key.data.size = 6
    key.data.use_shadow = True
    look_at(key, (0, 0, 2))
    bpy.ops.object.light_add(type="AREA", location=(5, 2, 7))
    fill = bpy.context.object
    fill.data.energy = 700
    fill.data.size = 7
    fill.data.use_shadow = True
    look_at(fill, (0, 0, 2))
    return scene



def add_scene_environment(setting, index, start, end):
    accent_colors = [(0.98,0.42,0.28),(0.98,0.76,0.22),(0.25,0.66,0.88),(0.32,0.76,0.42),(0.94,0.48,0.68),(0.72,0.55,0.92)]
    accent = material('SceneAccent_%d' % index, accent_colors[index % len(accent_colors)])
    trunk = material('SceneTrunk_%d' % index, (0.34,0.18,0.10))
    leaves = material('SceneLeaves_%d' % index, (0.12,0.42,0.20))
    for side in (-1, 1):
        for j in range(3):
            flower = sphere('SceneFlower_%d_%d_%d' % (index,side,j), (side*(2.5+j*0.55),-0.15,0.18+(j%2)*0.08), (0.18,0.18,0.18), accent)
            key_visibility(flower,start,end)
            flower.rotation_euler[1] = -0.10
            flower.keyframe_insert(data_path="rotation_euler", frame=start)
            flower.rotation_euler[1] = 0.10
            flower.keyframe_insert(data_path="rotation_euler", frame=(start+end)//2)
            flower.rotation_euler[1] = -0.10
            flower.keyframe_insert(data_path="rotation_euler", frame=end)
    cloud_mat = material('SceneCloud_%d' % index, (0.92,0.97,1.0), 0.95)
    cloud = bpy.data.objects.new('SceneCloudRoot_%d' % index, None)
    bpy.context.collection.objects.link(cloud)
    cloud.location = (-4.8, 3.6, 5.2 + (index % 2) * 0.35)
    cloud.keyframe_insert(data_path="location", frame=start)
    cloud.location.x = 4.8
    cloud.location.z += 0.18
    cloud.keyframe_insert(data_path="location", frame=end)
    for ci, (cx, cz, size) in enumerate([(-0.45,0,0.48),(0,0.16,0.62),(0.48,0,0.43)]):
        puff = sphere('SceneCloudPuff_%d_%d' % (index,ci), (cx,0,cz), (size,0.20,size*0.68), cloud_mat, cloud)
        key_visibility(puff,start,end)
    key_visibility(cloud,start,end)
    if setting in ('forest','woodland','meadow','garden'):
        for side in (-1,1):
            x=side*(3.25+(index%2)*0.15)
            bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=0.22,depth=2.3,location=(x,2.5,1.0))
            tree=bpy.context.object
            tree.name='SceneTreeTrunk_%d_%d'%(index,side)
            tree.data.materials.append(trunk)
            key_visibility(tree,start,end)
            crown=sphere('SceneTreeCrown_%d_%d'%(index,side),(x,2.5,2.5),(1.05,0.8,1.1),leaves)
            key_visibility(crown,start,end)
            crown.rotation_euler[1] = -0.035
            crown.keyframe_insert(data_path="rotation_euler", frame=start)
            crown.rotation_euler[1] = 0.035
            crown.keyframe_insert(data_path="rotation_euler", frame=(start+end)//2)
            crown.rotation_euler[1] = -0.035
            crown.keyframe_insert(data_path="rotation_euler", frame=end)
    elif setting in ('pond','lake','stream'):
        water=material('SceneWater_%d'%index,(0.12,0.48,0.82),0.25)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=2.2,depth=0.06,location=(0,2.0,-0.02))
        pool=bpy.context.object
        pool.name='ScenePond_%d'%index
        pool.data.materials.append(water)
        key_visibility(pool,start,end)
        pool.scale = (1.0,1.0,1.0)
        pool.keyframe_insert(data_path="scale", frame=start)
        pool.scale = (1.06,0.94,1.0)
        pool.keyframe_insert(data_path="scale", frame=(start+end)//2)
        pool.scale = (1.0,1.0,1.0)
        pool.keyframe_insert(data_path="scale", frame=end)
    elif setting in ('hill','mountain','meadow_hill'):
        for side in (-1,1):
            rock=sphere('SceneHillRock_%d_%d'%(index,side),(side*3.0,2.8,0.15),(1.0,0.7,0.45),accent)
            key_visibility(rock,start,end)
    # No flat white cloud discs: keep the upper frame clear and uncluttered.


def build_story(data, output, fps):
    scenes = data["scenes"]
    total_seconds = int(data["duration_seconds"])
    # Enforce a crisp portrait master even when an old low-quality preset is supplied.
    fps = max(12, int(fps))
    requested_width, requested_height = data.get("resolution", [W, H])
    width, height = max(720, int(requested_width)), max(1280, int(requested_height))
    scene = setup_scene(width, height, fps, total_seconds * fps)
    ground_mat = material("MeadowGround", (0.25, 0.58, 0.30))
    hill_mat = material("HillGreen", (0.38, 0.70, 0.40))
    sky_mat = material("SkyBlue", (0.42, 0.72, 0.88))
    sun_mat = material("SunGold", (1.0, 0.78, 0.28))
    caption_mat = material("CaptionWhite", (1,1,1))
    title_mat = material("TitleNavy", (0.08,0.16,0.22))
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-0.12))
    bpy.context.object.data.materials.append(ground_mat)
    # A true sky backdrop prevents the old flat green world from filling the frame.
    sky_backdrop = material("SoftSkyBackdrop", (0.38, 0.68, 0.88), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 8.5, 6.0))
    sky_plane = bpy.context.object
    sky_plane.name = "SoftSkyBackdrop"
    sky_plane.rotation_euler[0] = math.pi / 2
    sky_plane.data.materials.append(sky_backdrop)
    # Layered, rolling hills add depth behind the characters.
    far_hill = material("FarHillGreen", (0.30, 0.58, 0.40), 1.0)
    sphere("BackgroundHillLeft", (-5, 4.0, 0.5), (5,0.7,2.0), far_hill)
    sphere("BackgroundHillRight", (5, 4.0, 0.3), (5,0.7,1.7), hill_mat)
    sphere("StorySun", (3.0, 7.9, 6.8), (0.72,0.22,0.72), sun_mat)
    # Keep the foreground clear; the former oversized path competed with the cast.
    timing_file = Path("leo-mia-dialogue-timing.json")
    dialogue_events = json.loads(timing_file.read_text(encoding="utf-8")) if timing_file.is_file() else []
    elapsed = 0
    for si, item in enumerate(scenes):
        start = elapsed * fps + 1
        end = (elapsed + int(item["duration_seconds"])) * fps
        camera = scene.camera
        base_x = ((si % 3) - 1) * 0.65
        base_z = 7.2 + (0.25 if si % 2 else 0.0)
        camera.location = (base_x - 0.22, -17.0, base_z)
        look_at(camera, (0, 0, 2.4 + (0.12 if si % 2 else 0.0)))
        camera.keyframe_insert(data_path="location", frame=start)
        camera.keyframe_insert(data_path="rotation_euler", frame=start)
        camera.location = (base_x + 0.22, -16.65, base_z + 0.10)
        look_at(camera, (0.10, 0, 2.45 + (0.12 if si % 2 else 0.0)))
        camera.keyframe_insert(data_path="location", frame=end)
        camera.keyframe_insert(data_path="rotation_euler", frame=end)
        add_scene_environment(item.get("setting", "meadow"), si, start, end)
        actors = item.get("characters", [])
        # Keep the cast visually separated in portrait framing. Character heads
        # and the lion mane are wide; raw story x-coordinates can make them overlap.
        desired = sorted(
            (float(actor.get("x", 0.5)) * 4 - 2, idx)
            for idx, actor in enumerate(actors)
        )
        actor_x = {}
        if len(desired) == 2 and desired[1][0] - desired[0][0] < 2.05:
            actor_x[desired[0][1]] = -1.05
            actor_x[desired[1][1]] = 1.05
        elif len(desired) > 2:
            spacing = 1.85
            left = -spacing * (len(desired) - 1) / 2
            for order, (_, idx) in enumerate(desired):
                actor_x[idx] = left + order * spacing
        else:
            actor_x = {idx: x for x, idx in desired}
        for idx, actor in enumerate(actors):
            add_character(
                actor, idx, start, end, fps, item.get("action", "idle"),
                dialogue_events, root_x=actor_x[idx]
            )
        # Remove floating 3D text: it overlapped the cast and created a distracting
        # opaque-looking slab in the review frame. Add readable captions in post.
        # Keep the story prop smaller and behind the characters.
        # The ball is animated independently and appears throughout the shared-ball story.
        ball_colors = [
            (0.98, 0.25, 0.20),
            (0.98, 0.72, 0.12),
            (0.20, 0.58, 0.96),
            (0.28, 0.78, 0.42),
            (0.98, 0.42, 0.68),
            (0.98, 0.25, 0.20),
        ]
        ball_mat = material("StoryBall_%d" % si, ball_colors[si % len(ball_colors)])
        ball = sphere("StoryBall_%d" % si, (0.0, 0.85, 0.58), (0.30, 0.30, 0.30), ball_mat)
        key_visibility(ball, start, end)
        # Gentle bounce and side-to-side movement across this scene.
        ball.location = (-0.85, 0.85, 0.58)
        ball.keyframe_insert(data_path="location", frame=start)
        mid = (start + end) // 2
        ball.location = (0.0, 0.85, 0.95)
        ball.keyframe_insert(data_path="location", frame=mid)
        ball.location = (0.85, 0.85, 0.58)
        ball.keyframe_insert(data_path="location", frame=end)
        elapsed += int(item["duration_seconds"])
    scene.render.filepath = str(output.resolve())
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)


def main():
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("story", type=Path)
    parser.add_argument("--output", type=Path, default=Path("kids-story-3d.mp4"))
    parser.add_argument("--fps", type=int, default=FPS)
    parser.add_argument("--allow-short-render", action="store_true", help="Allow a short loop segment for fast episode assembly.")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.story.read_text(encoding="utf-8"))
        validate_story(data, min_duration=1 if args.allow_short_render else 300)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"Invalid story: {exc}")
    if not 1 <= args.fps <= 60:
        raise SystemExit("--fps must be between 1 and 60.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    build_story(data,args.output,args.fps)
    if not args.output.is_file() or args.output.stat().st_size == 0:
        raise SystemExit("Blender finished without creating a non-empty output video.")
    print("Rendered 3D story:",args.output)


if __name__ == "__main__":
    main()