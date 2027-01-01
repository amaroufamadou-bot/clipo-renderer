#!/usr/bin/env python3
"""Detailed automated QA against the Wealth Factory visual reference profile.

The checks are measurable proxies, not a substitute for human judgement of story,
semantic accuracy, exact mascot anatomy or artistic quality.
"""
from __future__ import annotations
import hashlib, json, math, re, shutil, subprocess, sys, tempfile, wave
from pathlib import Path
from statistics import mean, median
from PIL import Image, ImageStat, ImageFilter

VIDEO=Path(__import__("os").environ.get("CLIPO_QA_VIDEO","output/clipo-video.mp4"))
SRT=Path(__import__("os").environ.get("CLIPO_QA_SRT","output/subtitles.srt"))
META=Path(__import__("os").environ.get("CLIPO_QA_META","output/metadata.json"))
PROFILE=Path(__import__("os").environ.get("CLIPO_QA_PROFILE","quality/wealth-factory-reference.json"))
REPORT=Path(__import__("os").environ.get("CLIPO_QA_REPORT","output/verification-report.json"))
FRAME_ANALYSIS=[]

def cmd(args):
    return subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)

def parse_srt(path,duration):
    if not path.is_file(): return {"ok":False,"cues":0,"detail":"SRT absent"}
    raw=path.read_text(encoding="utf-8-sig").strip()
    pattern=r"(?m)^\s*(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})\s*$"
    def sec(x):
        h,m,r=x.split(":"); s,ms=r.split(",")
        return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
    records=[]
    for block in re.split(r"\n\s*\n",raw):
        lines=[line.strip() for line in block.splitlines() if line.strip()]
        timing=next((line for line in lines if "-->" in line),None)
        if not timing: continue
        match=re.fullmatch(pattern,timing)
        if not match: return {"ok":False,"cues":len(records),"detail":"malformed subtitle timing"}
        start,end=match.groups()
        text=" ".join(line for line in lines if line!=timing and not line.isdigit()).strip()
        records.append((sec(start),sec(end),text))
    valid=bool(records) and all(a<b<=duration+0.25 for a,b,_ in records)
    ordered=all(records[i][0]<=records[i+1][0] for i in range(len(records)-1))
    overlap_free=all(records[i][1]<=records[i+1][0]+0.02 for i in range(len(records)-1))
    text_valid=all(bool(text) and 1<=len(text.split())<=6 for _,_,text in records)
    ok=valid and ordered and overlap_free and text_valid
    details=[]
    if not valid: details.append("invalid or out-of-range cue duration")
    if not ordered: details.append("cues are not ordered")
    if not overlap_free: details.append("subtitle cues overlap")
    if not text_valid: details.append("empty or oversized subtitle cue")
    if ok: details.append("ordered, non-overlapping, readable cues within video")
    return {"ok":ok,"cues":len(records),"text_lines":len(records),"detail":"; ".join(details)}


def subtitle_word_coverage(path, manifest):
    """Require every spoken scene word to appear, in order, in the SRT captions."""
    if not path.is_file() or not isinstance(manifest, list) or not manifest:
        return False, "SRT or scene narration manifest missing"
    raw = path.read_text(encoding="utf-8-sig")
    caption_lines = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        timing = next((line for line in lines if "-->" in line), None)
        if timing:
            caption_lines.extend(line for line in lines if line != timing and not line.isdigit())
    token_pattern = r"\b[\wÀ-ÿ'-]+\b"
    expected = re.findall(token_pattern, " ".join(str(item.get("narration", "")) for item in manifest).lower())
    actual = re.findall(token_pattern, " ".join(caption_lines).lower())
    if expected == actual:
        return True, f"all {len(expected)} narration tokens are captioned in order"
    mismatch = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b), min(len(expected), len(actual)))
    missing = expected[mismatch:mismatch+6]
    extra = actual[mismatch:mismatch+6]
    return False, f"caption text differs from narration at token {mismatch+1}; expected={missing}, actual={extra}; narration={len(expected)} tokens, captions={len(actual)} tokens"

def color_share(im, target, tolerance):
    px=list(im.convert("RGB").resize((120,214)).getdata())
    close=0
    for p in px:
        if sum((p[i]-target[i])**2 for i in range(3))**0.5 <= tolerance: close+=1
    return close/max(1,len(px))

def frame_metrics(path,profile):
    im=Image.open(path).convert("RGB")
    small=im.resize((270,480))
    stat=ImageStat.Stat(small)
    gray=small.convert("L")
    edges=gray.filter(ImageFilter.FIND_EDGES)
    edge_mean=ImageStat.Stat(edges).mean[0]
    colors=profile["reference_style"]["palette"]
    tol=profile["reference_style"]["palette_tolerance_rgb"]
    shares={name:color_share(small,tuple(rgb),tol) for name,rgb in colors.items()}
    # Explicitly measure the old pale palette that caused the previous rejected render.
    forbidden_colors={
        "cream":(249,246,235),
        "beige":(226,219,201),
        "tan":(210,190,160),
        "mint":(207,226,211),
    }
    forbidden={name:color_share(small,rgb,28) for name,rgb in forbidden_colors.items()}
    dark=sum(1 for v in gray.resize((90,160)).getdata() if v<18)/(90*160)
    bright=sum(1 for v in gray.resize((90,160)).getdata() if v>245)/(90*160)
    # Subtitles/important labels should not be pushed to the extreme bottom edge.
    lower=gray.crop((0,390,270,480))
    lower_edges=ImageStat.Stat(lower.filter(ImageFilter.FIND_EDGES)).mean[0]
    mean_luminance=ImageStat.Stat(gray).mean[0]
    return {"palette_share":shares,"forbidden_palette_share":forbidden,"dark_pixel_ratio":dark,"clipped_bright_ratio":bright,
            "mean_luminance":mean_luminance,"edge_detail":edge_mean,"lower_third_edge_detail":lower_edges}

def brightness_gate(mean_luminance, minimum=38.0):
    """Reject underexposed frames that remain technically decodable but unreadable on phones."""
    return float(mean_luminance) >= minimum


def scene_narration_pace_gate(manifest, max_words_per_second=3.1, min_words_per_second=0.65):
    """Check narration speed scene by scene using retained audio duration metadata.

    This is a conservative pace proxy, not phoneme-level speech alignment. It
    catches scenes whose narration is likely rushed while allowing deliberate
    pauses and short scene beats.
    """
    if not isinstance(manifest, list) or not manifest:
        return False, "scene narration manifest missing"
    rates = []
    issues = []
    token_pattern = r"\b[\wÀ-ÿ'-]+\b"
    for item in manifest:
        if not isinstance(item, dict):
            return False, "invalid scene record"
        narration = str(item.get("narration", "")).strip()
        try:
            duration = float(item.get("voice_duration_seconds", item.get("duration_seconds", 0)))
        except (TypeError, ValueError):
            duration = 0
        words = len(re.findall(token_pattern, narration))
        if not narration or duration <= 0 or words <= 0:
            issues.append(f"{item.get('scene_id', '?')}: missing narration or duration")
            continue
        rate = words / duration
        rates.append(rate)
        if rate > max_words_per_second:
            issues.append(f"{item.get('scene_id', '?')}: {rate*60:.0f} words/min (max {max_words_per_second*60:.0f})")
        elif rate < min_words_per_second:
            issues.append(f"{item.get('scene_id', '?')}: {rate*60:.0f} words/min (min {min_words_per_second*60:.0f})")
    if issues:
        return False, "; ".join(issues[:8])
    if not rates:
        return False, "no measurable narration scenes"
    return True, (f"{len(rates)} scenes within {min_words_per_second*60:.0f}–"
                  f"{max_words_per_second*60:.0f} words/min; "
                  f"mean {mean(rates)*60:.0f} words/min, peak {max(rates)*60:.0f} words/min")



def global_narration_pace_gate(manifest, voice_path, min_wpm=125, max_wpm=138, final_hold_seconds=1.5, section_pause_seconds=1.5):
    """Measure continuous spoken narration while excluding the intentional silent CTA hold."""
    if not isinstance(manifest, list) or not manifest or not Path(voice_path).is_file():
        return False, "complete narration waveform or scene manifest missing"
    words = len(re.findall(r"\b[\wÀ-ÿ'-]+\b",
                           " ".join(str(item.get("narration", "")) for item in manifest)))
    try:
        with wave.open(str(voice_path), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
            duration -= float(final_hold_seconds)
        duration -= max(0, len(manifest) - 1) * float(section_pause_seconds)
    except (OSError, wave.Error, ZeroDivisionError):
        return False, "complete narration waveform could not be measured"
    if words <= 0 or duration <= 0:
        return False, "complete narration has no measurable words or duration"
    wpm = words * 60.0 / duration
    ok = min_wpm <= wpm <= max_wpm
    return ok, f"{words} words over {duration:.2f}s = {wpm:.0f} words/min; accepted spoken range {min_wpm}–{max_wpm} after excluding the {final_hold_seconds:.1f}s CTA hold"


def scene_visual_similarity_gate(manifest, base_dir, duplicate_distance=4.0, max_duplicate_pairs=0):
    """Reject repeated source frames using a conservative grayscale pixel-distance proxy.

    This detects near-identical generated cards/backgrounds even when scene IDs and
    narration differ. It is not semantic image understanding; human review remains
    necessary for whether a distinct image actually illustrates its narration.
    """
    if not isinstance(manifest, list) or len(manifest) < 2:
        return False, "at least two scene visuals are required"
    root = Path(base_dir).resolve()
    visuals = []
    for item in manifest:
        if not isinstance(item, dict):
            return False, "invalid scene record"
        name = item.get("source_visual_file")
        rel = Path(name) if isinstance(name, str) else Path("/")
        if not name or rel.is_absolute() or ".." in rel.parts:
            return False, f"{item.get('scene_id', '?')}: unsafe visual path"
        candidates = [root / rel]
        if rel.parts and rel.parts[0] != "work":
            candidates.append(root / "work" / rel)
        path = next((p.resolve() for p in candidates
                     if p.is_file() and p.resolve().is_relative_to(root)), None)
        if path is None:
            return False, f"{item.get('scene_id', '?')}: visual asset missing or outside episode folder"
        # Original animations are represented by rendered clips, not by the
        # placeholder still image retained for editing. Compare a frame from the
        # actual animation so repeated placeholder canvases do not create false
        # duplicate alarms (or hide genuinely repeated motion scenes).
        if item.get("visual_type") == "original_animation":
            clip_name = item.get("rendered_clip_file")
            clip_rel = Path(clip_name) if isinstance(clip_name, str) else Path("/")
            if not clip_name or clip_rel.is_absolute() or ".." in clip_rel.parts:
                return False, f"{item.get('scene_id', '?')}: unsafe rendered clip path"
            clip_candidates = [root / clip_rel]
            if clip_rel.parts and clip_rel.parts[0] != "work":
                clip_candidates.append(root / "work" / clip_rel)
            clip_path = next((p.resolve() for p in clip_candidates
                              if p.is_file() and p.resolve().is_relative_to(root)), None)
            if clip_path is None:
                return False, f"{item.get('scene_id', '?')}: rendered animation clip missing or outside episode folder"
            try:
                duration = max(0.0, float(item.get("duration_seconds", 0) or 0))
            except (TypeError, ValueError):
                duration = 0.0
            samples = []
            # Sample multiple moments: a midpoint alone can miss repeated
            # layouts when small animated accents occupy different positions.
            for fraction in (0.20, 0.50, 0.80):
                with tempfile.NamedTemporaryFile(suffix=".jpg") as frame:
                    result = cmd(["ffmpeg", "-v", "error", "-ss",
                                  str(duration * fraction), "-i", str(clip_path),
                                  "-frames:v", "1", "-vf", "scale=64:114",
                                  "-y", frame.name])
                    if result.returncode != 0:
                        return False, f"{item.get('scene_id', '?')}: rendered animation frame extraction failed"
                    try:
                        with Image.open(frame.name) as source:
                            samples.append(source.convert("L").resize((64, 114)))
                    except (OSError, ValueError):
                        return False, f"{item.get('scene_id', '?')}: rendered animation frame cannot be decoded"
            # Build a low-frequency composition signature. Blur before downsampling
            # to suppress changing captions, tiny particles and moving accents while
            # retaining the placement/size of the main cards, character and props.
            composition = []
            for sample in samples:
                composition.append(
                    sample.filter(ImageFilter.GaussianBlur(radius=2.0)).resize((24, 43))
                )
            visuals.append((str(item.get("scene_id", "?")), samples, composition))
        else:
            try:
                with Image.open(path) as source:
                    still = source.convert("L").resize((64, 114))
                    visuals.append((str(item.get("scene_id", "?")), [still],
                                    [still.filter(ImageFilter.GaussianBlur(radius=2.0)).resize((24, 43))]))
            except (OSError, ValueError):
                return False, f"{item.get('scene_id', '?')}: visual asset cannot be decoded"
    duplicates = []
    composition_repeats = []
    for index, (scene_id, images, compositions) in enumerate(visuals):
        for other_id, other_images, other_compositions in visuals[index + 1:]:
            distances = []
            for image in images:
                pixels = list(image.getdata())
                for other in other_images:
                    distances.append(mean(abs(a - b) for a, b in zip(pixels, list(other.getdata()))))
            # A single coincident animation frame is not enough to call two
            # scenes duplicates. Use the median across all cross-samples.
            distance = median(distances)
            if distance <= duplicate_distance:
                duplicates.append((scene_id, other_id, distance))

    # Consecutive scenes need a stronger editorial transition than a change of
    # wording or a small moving accent. Compare blurred, low-resolution layout
    # signatures only for adjacent beats: this targets repeated card geometry
    # without penalizing a deliberate return to a visual motif later in a story.
    for index in range(len(visuals) - 1):
        scene_id, _, compositions = visuals[index]
        other_id, _, other_compositions = visuals[index + 1]
        layout_distances = [
            mean(abs(a - b) for a, b in zip(left.getdata(), right.getdata()))
            for left in compositions for right in other_compositions
        ]
        layout_distance = median(layout_distances)
        if layout_distance <= 7.5:
            composition_repeats.append((scene_id, other_id, layout_distance))

    ok = len(duplicates) <= max_duplicate_pairs and not composition_repeats
    examples = ", ".join(f"{a}/{b} ({d:.2f})" for a, b, d in duplicates[:4])
    layouts = ", ".join(f"{a}/{b} ({d:.2f})" for a, b, d in composition_repeats[:6])
    detail = (f"{len(duplicates)} near-duplicate scene pairs; pixel threshold {duplicate_distance:.1f}/255; "
              f"{len(composition_repeats)} consecutive repeated layouts; layout threshold 7.5/255"
              + (f"; duplicate examples: {examples}" if examples else "")
              + (f"; layout examples: {layouts}" if layouts else ""))
    return ok, detail

def pale_palette_gate(frame_data, max_sustained_share=0.15, window=3):
    """Reject sustained pale styling without penalizing brief documentary shots.

    A global average wrongly rejects a video when a small number of legitimate
    licensed-footage frames contain cream/beige/mint colours. The gate instead
    blocks only when a rolling window of consecutive sampled frames remains
    dominated by the rejected palette.
    """
    if not isinstance(frame_data, list) or not frame_data:
        return False, "no sampled frames"
    shares = [
        sum(float(frame.get("forbidden_palette_share", {}).get(name, 0) or 0)
            for name in ("cream", "beige", "tan", "mint"))
        for frame in frame_data
    ]
    if len(shares) < window:
        peak = max(shares)
        ok = peak <= max_sustained_share
        return ok, f"peak pale-palette frame share {peak*100:.1f}%; limit {max_sustained_share*100:.0f}%"
    rolling = [mean(shares[i:i+window]) for i in range(len(shares)-window+1)]
    peak = max(rolling)
    ok = peak <= max_sustained_share
    return ok, f"maximum {window}-sample rolling pale-palette share {peak*100:.1f}%; limit {max_sustained_share*100:.0f}%"


def validate_scene_manifest(manifest, scene_count, base_dir):
    """Validate stable scene IDs, narration fingerprints and retained editable assets."""
    if not isinstance(manifest, list) or len(manifest) != scene_count or not manifest:
        return False, "scene count does not match the manifest"
    seen = set()
    bundle_root = Path(base_dir).resolve()
    def contained_file(candidate):
        try:
            resolved = candidate.resolve(strict=True)
            resolved.relative_to(bundle_root)
            return resolved if resolved.is_file() else None
        except (OSError, ValueError):
            return None
    required_files = ("source_visual_file", "voice_file", "rendered_clip_file")
    for item in manifest:
        if not isinstance(item, dict):
            return False, "scene record is not an object"
        scene_id = item.get("scene_id")
        if not isinstance(scene_id, str) or not re.fullmatch(r"scene-\d{3}", scene_id) or scene_id in seen:
            return False, "scene IDs must be unique scene-NNN values"
        seen.add(scene_id)
        narration = item.get("narration")
        fingerprint = item.get("narration_sha256")
        if not isinstance(narration, str) or not narration.strip() or not isinstance(fingerprint, str):
            return False, f"{scene_id}: narration or fingerprint missing"
        expected = hashlib.sha256(narration.encode("utf-8")).hexdigest()
        if fingerprint != expected:
            return False, f"{scene_id}: narration fingerprint mismatch"
        if "source_metadata_sha256" in item:
            source_record = item.get("source")
            if not isinstance(source_record, dict):
                return False, f"{scene_id}: source metadata is missing or invalid"
            source_payload = json.dumps(
                source_record, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            )
            expected_source_hash = hashlib.sha256(source_payload.encode("utf-8")).hexdigest()
            if item.get("source_metadata_sha256") != expected_source_hash:
                return False, f"{scene_id}: source attribution/licence metadata fingerprint mismatch"
        voice_asset = None
        for key in required_files:
            filename = item.get(key)
            relative = Path(filename) if isinstance(filename, str) else Path("/")
            if (not isinstance(filename, str) or not filename or relative.is_absolute()
                    or ".." in relative.parts or not relative.parts):
                return False, f"{scene_id}: unsafe or missing {key}"
            # Accept both manifest conventions used by existing renderer builds:
            # paths relative to output/ (work/...) and paths relative to output/work/.
            candidates = [bundle_root / relative]
            if relative.parts[0] != "work":
                candidates.append(bundle_root / "work" / relative)
            resolved_asset = next((resolved for candidate in candidates
                                   if (resolved := contained_file(candidate)) is not None), None)
            if resolved_asset is None:
                return False, f"{scene_id}: retained asset {filename} is missing or escapes the episode bundle"
            hash_fields = {
                "source_visual_file": "source_visual_sha256",
                "voice_file": "voice_sha256",
                "rendered_clip_file": "rendered_clip_sha256",
            }
            hash_field = hash_fields[key]
            if hash_field in item:
                expected_digest = str(item.get(hash_field, "")).lower()
                if not re.fullmatch(r"[0-9a-f]{64}", expected_digest):
                    return False, f"{scene_id}: invalid {hash_field} fingerprint"
                digest = hashlib.sha256()
                with resolved_asset.open("rb") as asset:
                    for chunk in iter(lambda: asset.read(1024 * 1024), b""):
                        digest.update(chunk)
                if digest.hexdigest() != expected_digest:
                    return False, f"{scene_id}: {key} fingerprint mismatch"
            if key == "voice_file":
                voice_asset = resolved_asset
        # New renderer manifests retain the exact Piper WAV duration. Verify the
        # actual file header so a stale or truncated voice asset cannot pass QA.
        if "voice_duration_seconds" in item:
            try:
                declared = float(item.get("voice_duration_seconds"))
                voice_path = voice_asset
                if voice_path is None or declared <= 0:
                    return False, f"{scene_id}: invalid declared voice duration or missing WAV"
                with wave.open(str(voice_path), "rb") as wav:
                    actual = wav.getnframes() / float(wav.getframerate())
                if abs(actual - declared) > 0.06:
                    return False, f"{scene_id}: WAV duration {actual:.3f}s differs from manifest {declared:.3f}s"
            except (wave.Error, EOFError, OSError, TypeError, ValueError, ZeroDivisionError):
                return False, f"{scene_id}: voice WAV is unreadable or has invalid duration metadata"
    return True, f"{len(manifest)} scene records with unique IDs, matching narration hashes, retained assets and verified voice durations"



def score_visual_relevance(narration, source):
    """Deterministic bilingual topic-match proxy; not an AI judgement of scene meaning."""
    import unicodedata

    def normalize(value):
        value = unicodedata.normalize("NFKD", str(value or "").lower())
        value = "".join(ch for ch in value if not unicodedata.combining(ch))
        return re.sub(r"[^a-z0-9]+", " ", value).strip()

    spoken = normalize(narration)
    visual = normalize(" ".join((
        str(source.get("title", "")),
        str(source.get("description", "")),
        " ".join(str(x) for x in source.get("tags", []) if isinstance(x, str))
            if isinstance(source.get("tags", []), list) else "",
    )))
    if not spoken or not visual:
        return False, "narration or visual source description missing"

    # Explicit French household-expense rule: bills/receipts qualify, generic coins do not.
    expense_triggers = ("depense", "depenses", "indispensable", "indispensables",
                        "facture", "factures", "loyer", "loyers", "courses")
    expense_visuals = ("household", "expense", "expenses", "calculator", "receipt",
                       "receipts", "utility", "utilities", "invoice", "bill", "bills",
                       "rent", "grocery", "groceries", "shopping list", "price tag")
    if any(re.search(r"\b" + re.escape(term) + r"\b", spoken)
           for term in expense_triggers):
        expense_hits = [term for term in expense_visuals
                        if re.search(r"\b" + re.escape(normalize(term)) + r"\b", visual)]
        if expense_hits:
            return True, "matched household-expense subject: " + ", ".join(expense_hits[:3])

    concepts = [
        (("panne", "reparation", "facture", "imprevu", "electromenager", "fuite"),
         ("repair", "appliance", "household", "maintenance", "plumbing", "electric",
          "home", "microwave", "refrigerator", "washing machine", "laundry", "bill")),
        (("depense", "depenses", "budget", "indispensable", "indispensables", "loyer", "loyers", "course", "courses", "achat", "achats", "prix"),
         ("household", "expense", "expenses", "calculator", "receipt", "receipts",
          "utility bill", "utilities", "rent", "grocery", "groceries", "invoice",
          "bill", "cost of living", "shopping list", "price tag", "budget")),
        (("virement", "revenu", "automatique", "transfert", "salaire", "compte"),
         ("bank", "transfer", "mobile banking", "online banking", "payment", "salary",
          "income", "payroll")),
        (("emprunter", "emprunt", "credit", "pret", "dette", "endetter"),
         ("debt", "credit", "loan", "borrowing", "financial planning", "finance")),
        (("interet", "capital", "invest", "rendement", "placement", "bourse", "action", "etf"),
         ("stock", "exchange", "trading", "investment", "investing", "portfolio",
          "dividend", "bond", "interest rate", "financial market")),
        (("epargne", "economiser", "economies", "reserve", "tirelire", "mettre de cote"),
         ("saving", "savings", "piggy bank", "savings account", "emergency fund",
          "deposit", "nest egg")),
    ]
    matched_groups = []
    matched_terms = []
    for triggers, candidates in concepts:
        if any(re.search(r"\b" + re.escape(term) + r"\b", spoken) for term in triggers):
            hits = [term for term in candidates
                    if re.search(r"\b" + re.escape(normalize(term)) + r"\b", visual)]
            if hits:
                matched_groups.append(triggers[0])
                matched_terms.extend(hits[:2])
    if matched_groups:
        return True, "matched " + ", ".join(sorted(set(matched_terms)))
    # A generic finance image is not enough: require a specific finance subject
    # rather than broad words such as "money", "cash" or "business".
    specific = ("bank", "banking", "investment", "investing", "stock", "trading",
                "budget", "savings", "saving", "loan", "credit", "currency",
                "financial market", "accounting", "tax", "insurance")
    hits = [term for term in specific
            if re.search(r"\b" + re.escape(term) + r"\b", visual)]
    return (bool(hits), "specific finance match " + ", ".join(hits[:3])
            if hits else "no specific topic match; generic money imagery is insufficient")


def accepted_license_label(value):
    """Return whether a retained source label names an accepted open licence."""
    return bool(re.search(r"CC0|Public Domain|CC BY(?:-SA)?(?:\s|$)|Attribution", str(value or ""), re.I))


def determine_status(score, checks, publish_threshold=78, hard_threshold=65):
    """A single failed measurable quality gate must prevent PASS."""
    if not isinstance(checks, list) or not checks:
        return "FAIL"
    hard_fails = sum(1 for item in checks if item.get("status") != "PASS")
    if score >= publish_threshold and hard_fails == 0:
        return "PASS"
    if score >= hard_threshold and hard_fails == 0:
        return "REVIEW"
    return "FAIL"


def main():
    profile=json.loads(PROFILE.read_text(encoding="utf-8"))
    ref=profile["reference_style"]
    weights=profile["scoring"]["weights"]
    checks=[]; warnings=[]; categories={}
    def check(name,ok,detail,category=None):
        checks.append({"name":name,"status":"PASS" if ok else "FAIL","detail":detail})
        if category:
            categories.setdefault(category,[]).append(100 if ok else 0)
    def fail(name,detail):
        checks.append({"name":name,"status":"FAIL","detail":detail})
    for tool in ("ffmpeg","ffprobe"):
        if not shutil.which(tool): fail("Required tool: "+tool,"not installed")
    if any(c["status"]=="FAIL" for c in checks): return finish(checks,warnings,0,profile)

    if not VIDEO.is_file() or VIDEO.stat().st_size<1_000_000:
        fail("MP4 file","missing or smaller than 1 MB"); return finish(checks,warnings,0,profile)
    probe=cmd(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(VIDEO)])
    try: info=json.loads(probe.stdout)
    except Exception:
        fail("MP4 metadata","ffprobe could not parse video"); return finish(checks,warnings,0,profile)
    streams=info.get("streams",[])
    v=next((x for x in streams if x.get("codec_type")=="video"),None)
    a=next((x for x in streams if x.get("codec_type")=="audio"),None)
    if not v or not a:
        fail("Audio/video streams","one or both streams missing"); return finish(checks,warnings,0,profile)
    duration=float(info.get("format",{}).get("duration") or 0)
    audio_duration=float(a.get("duration") or 0)
    audio_start=abs(float(a.get("start_time") or 0))
    check("Narration/audio coverage",audio_duration>0 and abs(audio_duration-duration)<=0.75,
          f"audio {audio_duration:.2f}s vs video {duration:.2f}s; maximum drift 0.75s","audio")
    check("Audio starts with the video",audio_start<=0.15,
          f"audio stream start offset {audio_start:.3f}s; maximum 0.15s","audio")
    w,h=int(v.get("width",0)),int(v.get("height",0))
    fps=0
    try:
        n,d=v.get("avg_frame_rate","0/1").split("/"); fps=float(n)/float(d)
    except Exception: pass
    technical=[
      ("1080x1920 vertical format",w==1080 and h==1920,f"{w}x{h}"),
      ("H.264 encoding",v.get("codec_name")==ref["video_codec"],str(v.get("codec_name"))),
      ("30 fps",29<=fps<=31,f"{fps:.2f} fps"),
      ("AAC audio",a.get("codec_name")==ref["audio"]["codec"],str(a.get("codec_name"))),
      ("Short-form duration",20<=duration<=80,f"{duration:.1f}s"),
      ("File bitrate",int(info.get("format",{}).get("bit_rate") or 0)>=300000,
       f"{int(info.get('format',{}).get('bit_rate') or 0):,} bit/s")
    ]
    for name,ok,detail in technical: check(name,ok,detail,"technical")
    decode=cmd(["ffmpeg","-v","error","-i",str(VIDEO),"-f","null","-"])
    check("Complete MP4 decode",decode.returncode==0,decode.stdout[-500:] or "No decode errors","technical")

    # Extract one frame every two seconds for repeatable visual inspection.
    frame_data=[]
    with tempfile.TemporaryDirectory(prefix="wf-qa-") as tmp:
        pattern=str(Path(tmp)/"frame-%04d.jpg")
        extract=cmd(["ffmpeg","-hide_banner","-loglevel","error","-i",str(VIDEO),"-vf","fps=1/2,scale=270:480",
                     "-q:v","4",pattern])
        frames=sorted(Path(tmp).glob("frame-*.jpg"))
        if extract.returncode!=0 or len(frames)<5:
            fail("Visual frame sampling","could not extract at least five representative frames")
        else:
            for frame_index,f in enumerate(frames):
                try:
                    metrics=frame_metrics(f,profile)
                    metrics["sample_second"]=frame_index*2
                    frame_data.append(metrics)
                except Exception as e: warnings.append("Frame analysis issue: "+str(e))
            if frames:
                thumbs=[]
                for f in frames:
                    im=Image.open(f).convert("RGB")
                    im.thumbnail((180,320))
                    thumbs.append(im.copy())
                cols=4; cell_w,cell_h=180,320
                rows=math.ceil(len(thumbs)/cols)
                sheet=Image.new("RGB",(cols*cell_w,rows*cell_h),(20,28,40))
                for i,im in enumerate(thumbs): sheet.paste(im,((i%cols)*cell_w,(i//cols)*cell_h))
                REPORT.parent.mkdir(parents=True,exist_ok=True)
                sheet.save(REPORT.parent/"verification-contact-sheet.jpg",quality=88,optimize=True)
    if frame_data:
        FRAME_ANALYSIS.extend(frame_data)
        dark=max(x["dark_pixel_ratio"] for x in frame_data)
        dark_count=sum(x["dark_pixel_ratio"]>.82 for x in frame_data)
        check("No sustained near-black scenes",dark_count==0,f"{dark_count} sampled frames >82% near-black","visual_quality")
        luminance=mean(x["mean_luminance"] for x in frame_data)
        check("Average frame brightness",brightness_gate(luminance),
              f"mean luminance {luminance:.1f}/255; minimum 38.0","visual_quality")
        edge=mean(x["edge_detail"] for x in frame_data)
        check("Visual detail / sharpness proxy",edge>=8,f"mean edge detail {edge:.1f}/255","visual_quality")
        clipped=mean(x["clipped_bright_ratio"] for x in frame_data)
        check("Highlight clipping proxy",clipped<.38,f"{clipped*100:.1f}% near-white pixels","visual_quality")
        palette={k:mean(x["palette_share"][k] for x in frame_data) for k in ref["palette"]}
        brand_share=palette["navy"]+palette["anthracite"]+palette["orange"]
        check("Wealth Factory palette resemblance",brand_share>=.30,
              "navy/anthracite/orange mean coverage "+", ".join(f"{k}={v*100:.1f}%" for k,v in palette.items())+"; minimum 30%","brand_palette")
        check("Orange identity accent visible",palette["orange"]>=.003,
              f"orange palette coverage {palette['orange']*100:.2f}%","brand_palette")
        forbidden={k:mean(x["forbidden_palette_share"][k] for x in frame_data)
                   for k in ("cream","beige","tan","mint")}
        forbidden_total=sum(forbidden.values())
        pale_ok, pale_detail = pale_palette_gate(frame_data)
        check("No sustained return to rejected pale palette",pale_ok,
              pale_detail+"; brief documentary shots are not penalized","brand_palette")
        # Consecutive frame histogram proxy: detect static/duplicated sequences.
        diffs=[]
        prev=None
        with tempfile.TemporaryDirectory(prefix="wf-diff-") as tmp:
            pattern=str(Path(tmp)/"f-%04d.jpg")
            cmd(["ffmpeg","-hide_banner","-loglevel","error","-i",str(VIDEO),"-vf","fps=1/2,scale=64:114",
                 "-q:v","8",pattern])
            tiny=sorted(Path(tmp).glob("f-*.jpg"))
            for f in tiny:
                im=Image.open(f).convert("L")
                if prev is not None:
                    a1=list(prev.getdata()); a2=list(im.getdata())
                    diffs.append(mean(abs(x-y) for x,y in zip(a1,a2)))
                prev=im
        avg_diff=mean(diffs) if diffs else 0
        check("Scene / motion diversity",avg_diff>=3.0,f"mean sampled frame difference {avg_diff:.2f}/255; minimum 3.0","scene_diversity")
        lower=mean(x["lower_third_edge_detail"] for x in frame_data)
        check("Lower-third visual activity",lower>=1.2,f"lower-third edge detail {lower:.1f}/255; subtitle visibility proxy only","subtitles")
        warnings.append("The mascot's exact anatomy, facial identity, gestures, story relevance and text correctness cannot be certified by colour statistics; manual visual review is required.")
        warnings.append("Palette similarity is a style proxy, not proof that the WF jacket, shield, orange hair lock and trainers are all correct.")

    srt=parse_srt(SRT,duration)
    check("Subtitle timing and content",srt["ok"],srt["detail"]+f"; {srt['cues']} cues","subtitles")
    meta_ok=False
    if META.is_file():
        try:
            meta=json.loads(META.read_text(encoding="utf-8"))
            meta_ok=bool(str(meta.get("title","")).strip()) and abs(float(meta.get("duration_seconds") or 0)-duration)<=2
        except Exception: pass
    check("Metadata valid and duration aligned",meta_ok,"metadata title/duration validated" if meta_ok else "invalid metadata or duration mismatch","technical")
    if meta_ok:
        manifest=meta.get("scene_manifest",[])
        counts=meta.get("visual_source_counts",{})
        subtitle_complete, subtitle_detail = subtitle_word_coverage(SRT, manifest)
        check("Subtitle text matches full narration", subtitle_complete, subtitle_detail, "subtitles")
        pace_ok, pace_detail = scene_narration_pace_gate(manifest)
        check("Scene narration pace", pace_ok, pace_detail, "audio")
        full_voice = META.parent / "work" / "voice-continuous.wav"
        global_pace_ok, global_pace_detail = global_narration_pace_gate(manifest, full_voice)
        check("Global narration pace", global_pace_ok, global_pace_detail, "audio")
        manifest_ok=(isinstance(manifest,list) and all(
            isinstance(item,dict) and item.get("visual_type") in
            ("licensed_video","licensed_photo","original_animation")
            and str(item.get("narration","")).strip() for item in manifest))
        manifest_assets_ok, manifest_detail = validate_scene_manifest(
            manifest, int(meta.get("scenes",0)), META.parent
        )
        check("Per-scene visual provenance",manifest_ok,
              f"{len(manifest)} scene records for {meta.get('scenes',0)} scenes; every scene must identify narration and visual type",
              "editorial_provenance")
        check("Scene-level editable asset manifest",manifest_assets_ok,manifest_detail,"editorial_provenance")
        visual_repeat_ok, visual_repeat_detail = scene_visual_similarity_gate(manifest, META.parent)
        check("No near-duplicate scene artwork", visual_repeat_ok, visual_repeat_detail,
              "scene_diversity")
        savings_topic=any(term in str(meta.get("title","")).lower() for term in
                          ("filet de sécurité","filet de securite","épargne de précaution","epargne de precaution"))
        licensed_video_count=int(counts.get("licensed_video",0) or 0)
        video_scenes=[item for item in manifest if item.get("visual_type")=="licensed_video"]
        video_paths=[str(item.get("source_visual_file","")).strip() for item in video_scenes]
        unique_video_paths=set(video_paths)
        check("Distinct documentary footage sources",
              len(video_paths)==len(unique_video_paths),
              f"{len(video_paths)} documentary scenes use {len(unique_video_paths)} distinct source files; repeated source files are rejected",
              "editorial_provenance")
        video_licences=[]
        for item in video_scenes:
            source=item.get("source") if isinstance(item.get("source"),dict) else {}
            video_licences.append(str(source.get("license","")))
        licences_ok=all(accepted_license_label(value) for value in video_licences)
        resolution_ok=all(
            max(int((item.get("source") or {}).get("width",0) or 0),
                int((item.get("source") or {}).get("height",0) or 0))>=1280
            for item in video_scenes)
        resolution_details=", ".join(
            f"{item.get('scene_id','?')}:{(item.get('source') or {}).get('width',0)}x{(item.get('source') or {}).get('height',0)}"
            for item in video_scenes)
        relevant_video_count=0
        relevance_details=[]
        for item in video_scenes:
            source=item.get("source") if isinstance(item.get("source"),dict) else {}
            relevant, relevance_detail=score_visual_relevance(item.get("narration",""),source)
            relevant_video_count+=int(relevant)
            relevance_details.append(f"{item.get('scene_id','?')}:{'matched' if relevant else 'unmatched'} ({relevance_detail})")
        if savings_topic:
            # This approved storyboard requires original, phrase-led animation, not stock cutaways.
            original_count=int(counts.get("original_animation",0) or 0)
            photo_count=int(counts.get("licensed_photo",0) or 0)
            visual_plan_ok=(not video_scenes and photo_count==0 and original_count==len(manifest))
            check("Emergency-savings storyboard uses only original animation",visual_plan_ok,
                  f"{original_count}/{len(manifest)} original animated scenes; {licensed_video_count} stock videos and {photo_count} stock photos (must both be zero)",
                  "editorial_provenance")
            check("Documentary footage relevance",not video_scenes,
                  "No documentary cutaways are permitted by this episode's approved storyboard.",
                  "editorial_provenance")
            check("Documentary licence and resolution checks",not video_scenes,
                  "No external documentary assets are used in this animated explainer.",
                  "editorial_provenance")
        elif not video_scenes:
            # Documentary-only checks are not applicable to episodes made entirely
            # from original animation. Do not treat an empty documentary set as failure.
            check("Documentary licence evidence retained",True,
                  "Not applicable: this episode contains no documentary footage.",
                  "editorial_provenance")
            check("Documentary footage resolution",True,
                  "Not applicable: this episode contains no documentary footage.",
                  "editorial_provenance")
            check("Footage relevance to narrated scene",True,
                  "Not applicable: this episode contains no documentary footage.",
                  "editorial_provenance")
        else:
            check("Documentary licence evidence retained",licences_ok,
                  f"{sum(accepted_license_label(value) for value in video_licences)}/{len(video_scenes)} documentary scenes retain an accepted licence label",
                  "editorial_provenance")
            check("Documentary footage resolution",resolution_ok,
                  f"All documentary sources must be at least 720p ({resolution_details})",
                  "editorial_provenance")
            relevance_ok=relevant_video_count==len(video_scenes)
            check("Footage relevance to narrated scene",relevance_ok,
                  f"{relevant_video_count}/{len(video_scenes)} documentary scenes have a specific bilingual topic match ({'; '.join(relevance_details)})",
                  "editorial_provenance")
        total_sources=sum(int(counts.get(k,0) or 0) for k in
                          ("licensed_video","licensed_photo","original_animation"))
        check("Visual source counts reconcile",total_sources==len(manifest),
              f"{total_sources} declared visual sources for {len(manifest)} scene records",
              "editorial_provenance")

    audio=cmd(["ffmpeg","-hide_banner","-i",str(VIDEO),"-af","loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json","-f","null","-"])
    matches=re.findall(r'\{\s*"input_i".*?\}',audio.stdout,re.S)
    if matches:
        try:
            loud=json.loads(matches[-1]); integrated=float(loud.get("input_i","-99")); peak=float(loud.get("input_tp","99"))
            check("Integrated loudness target", -19<=integrated<=-13,f"{integrated:.1f} LUFS; target -16 LUFS ±3","audio")
            check("True peak headroom",peak<=-1.0,f"{peak:.1f} dBTP; target ≤ -1.5 dBTP","audio")
        except Exception: warnings.append("Could not parse loudness measurement.")
    else: check("Integrated loudness measurement",False,"FFmpeg loudness analysis missing or unparsable","audio")

    # Weighted score: every measurable gate is blocking; no quality failure may be downgraded to a warning.
    scores={}
    for cat,weight in weights.items():
        vals=categories.get(cat,[])
        scores[cat]=round(mean(vals) if vals else 0,1)
    total_weight=sum(weights.values())
    score=round(sum(scores[k]*weights[k] for k in weights)/total_weight)
    failed_checks=sum(c["status"]!="PASS" for c in checks)
    threshold=profile["scoring"]["minimum_publish_score"]
    hard_threshold=profile["scoring"]["minimum_hard_gate_score"]
    status=determine_status(score, checks, threshold, hard_threshold)
    if status!="PASS":
        warnings.append(f"Publication blocked: score {score}/100; required {threshold}/100. Status={status}.")
    return finish(checks,warnings,score,profile,scores,status)

def finish(checks,warnings,score,profile,scores=None,status=None):
    if status is None:
        status="FAIL"
    video_hash = None
    if VIDEO.is_file():
        digest = hashlib.sha256()
        with VIDEO.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        video_hash = digest.hexdigest()
    report={"status":status,"score":score,"minimum_publish_score":profile["scoring"]["minimum_publish_score"],
            "video_path":str(VIDEO.resolve()),"video_sha256":video_hash,
            "category_scores":scores or {},"checks_passed":sum(c["status"]=="PASS" for c in checks),
            "checks_failed":sum(c["status"]=="FAIL" for c in checks),
            "checks_warned":sum(c["status"]=="WARN" for c in checks),
            "warnings":warnings,"reference_profile":profile["profile_name"],
            "checks":checks,"frame_analysis":FRAME_ANALYSIS,"contact_sheet":str(REPORT.parent / "verification-contact-sheet.jpg"),"human_review_required":True}
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    summary=__import__("os").environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:
            f.write(f"## Wealth Factory — analyse détaillée\n\n**{status} — {score}/100** (seuil de publication : {profile['scoring']['minimum_publish_score']}/100)\n\n")
            for k,v in (scores or {}).items(): f.write(f"- {k}: {v}/100\n")
            for c in checks: f.write(f"- {'✅' if c['status']=='PASS' else '❌' if c['status']=='FAIL' else '⚠️'} **{c['name']}** — {c['detail']}\n")
            for warning in warnings: f.write(f"- ⚠️ {warning}\n")
    return 0 if status=="PASS" else 1

if __name__=="__main__": sys.exit(main())
