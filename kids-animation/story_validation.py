"""Shared validation for Léo & Mia story JSON used by the 2D and 3D renderers."""

ACTIONS = {"idle", "walk", "run", "jump", "wave", "dance"}
EMOTIONS = {"happy", "curious", "worried", "thoughtful", "excited", "calm", "afraid", "terrified", "brave", "suspicious"}
ANIMALS = {"lion", "rabbit"}
AGES = {"2-5", "2–5", "3-5", "3–5", "8-12", "8–12"}


def validate_story(data, min_duration=300):
    if not isinstance(data, dict):
        raise ValueError("The story root must be a JSON object.")
    title = data.get("title", "Léo & Mia")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string.")
    duration = data.get("duration_seconds")
    if isinstance(duration, bool) or not isinstance(duration, int) or not min_duration <= duration <= 600:
        raise ValueError("Long-form stories must be 300–600 seconds (5–10 minutes); previews may be shorter.")
    if data.get("target_age") not in AGES:
        raise ValueError("Set target_age to an approved range: '2-5' (legacy) or '8-12' (horror-adventure).")
    genre = data.get("genre", "preschool")
    if genre not in {"preschool", "horror_adventure"}:
        raise ValueError("genre must be 'preschool' or 'horror_adventure'.")
    if genre == "horror_adventure" and data.get("target_age") not in {"8-12", "8–12"}:
        raise ValueError("Horror-adventure stories must target ages 8–12.")
    fps = data.get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 60:
        raise ValueError("fps must be an integer from 1 to 60.")
    resolution = data.get("resolution", [720, 1280])
    if (not isinstance(resolution, list) or len(resolution) != 2 or
            any(isinstance(v, bool) or not isinstance(v, int) or not 64 <= v <= 4096 for v in resolution)):
        raise ValueError("resolution must be [width, height] with integer dimensions from 64 to 4096.")
    if any(v % 2 for v in resolution):
        raise ValueError("H.264 output requires even width and height.")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("A story must contain at least one scene.")
    total = 0
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be an object.")
        for field in ("name", "setting", "line"):
            if field in scene and (not isinstance(scene[field], str) or (field == "name" and not scene[field].strip())):
                raise ValueError(f"Scene {index} {field} must be a valid string.")
        seconds = scene.get("duration_seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0:
            raise ValueError(f"Scene {index} must have a positive integer duration_seconds.")
        total += seconds
        scene_action = scene.get("action", "idle")
        if not isinstance(scene_action, str) or scene_action not in ACTIONS:
            raise ValueError(f"Unsupported scene action in scene {index}: {scene_action}")
        actors = scene.get("characters", [])
        if not isinstance(actors, list):
            raise ValueError(f"Scene {index} characters must be a list.")
        for actor_index, actor in enumerate(actors, 1):
            label = f"character {actor_index} in scene {index}"
            if not isinstance(actor, dict):
                raise ValueError(f"Every {label} must be an object.")
            name = actor.get("name", "Ami")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"{label} name must be a non-empty string.")
            animal = actor.get("animal", "rabbit")
            if not isinstance(animal, str) or animal not in ANIMALS:
                raise ValueError(f"{label} animal must be one of: lion, rabbit.")
            action = actor.get("action", scene_action)
            if not isinstance(action, str) or action not in ACTIONS:
                raise ValueError(f"Unsupported character action: {action}")
            emotion = actor.get("emotion", "happy")
            if not isinstance(emotion, str) or emotion not in EMOTIONS:
                raise ValueError(f"Unsupported character emotion: {emotion}")
            color = actor.get("color", "#E9A23B")
            if not isinstance(color, str) or len(color) != 7 or not color.startswith("#"):
                raise ValueError(f"{label} color must use #RRGGBB format.")
            try:
                int(color[1:], 16)
            except ValueError as exc:
                raise ValueError(f"{label} color must use #RRGGBB format.") from exc
            x = actor.get("x", 0.5)
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1:
                raise ValueError(f"{label} x position must be between 0 and 1.")
            speed = actor.get("speed", 1.0)
            if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not 0.1 <= speed <= 5:
                raise ValueError(f"{label} speed must be between 0.1 and 5.")
    if total != duration:
        raise ValueError("Scene durations must add up exactly to duration_seconds.")
    return scenes
