"""What your product's camera shows, as numbers: the angle of a knee, a thumb up, closed eyes, two cups (signals.json has
them all). Measured on the product itself: no picture leaves it for this."""

import collections
import math
import os
import statistics
import threading
import time

from .models import model, plain

WIDTH = 640      # pictures are looked at in this width: larger ones cost more and show no more
SURE = 0.5       # a point of the body counts from here
THING_SURE, STILL_SURE = 0.45, 0.25  # a thing counts from here; one that was there already stays until here
GONE = 0.8       # seconds after which what isn't seen any more is nothing
# How often each kind is looked at, at most (a second), when the board is quick enough.
OFTEN = {"body": 15, "hand": 8, "face": 8, "thing": 4}
QUICK = 80       # milliseconds: the full model of the body when a look takes less, else the light one

HANDS = {"Thumb_Up": "thumb_up", "Thumb_Down": "thumb_down", "Open_Palm": "open_palm", "Closed_Fist": "fist", "Victory": "victory",
         "Pointing_Up": "pointing_up", "ILoveYou": "love_you"}


class Camera:
    """The newest picture, and when it was taken. `source`: True for the one that its computer has, a camera's number (0),
    "pi" for the one on a Raspberry Pi's ribbon, an address (rtsp://…), a film, or your own function: it returns a picture as OpenCV has it (blue, green, red),
    or the bytes of a JPEG or a PNG."""

    def __init__(self, source=0):
        self.source, self.film = source, isinstance(source, (str, os.PathLike)) and os.path.isfile(source)
        self._newest, self._new, self._over = None, threading.Condition(), False
        self._cap = self._pi = None

    def open(self):
        import cv2

        if callable(self.source):
            return self
        if self.source is True:
            self.source = "pi" if _on_a_ribbon() else 0
        if self.source == "pi":
            from picamera2 import Picamera2  # comes with Raspberry Pi OS

            self._pi = Picamera2()
            self._pi.configure(self._pi.create_video_configuration(main={"size": (1280, 720), "format": "RGB888"}))
            self._pi.start()
        else:
            self._cap = cv2.VideoCapture(self.source if isinstance(self.source, int) else os.fspath(self.source))
            if not self._cap.isOpened():
                self._cap.release()
                raise ValueError(f"no camera at {self.source!r}. Another number: sees(1)? A function that returns a picture works too")
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not self.film:
            threading.Thread(target=self._follow, name="chrysty-camera", daemon=True).start()
        return self

    def _follow(self):
        while not self._over:
            try:
                picture = self._pi.capture_array() if self._pi else self._cap.read()[1]
            except Exception:  # the camera was unplugged
                picture = None
            if picture is None:
                time.sleep(0.2)
                continue
            with self._new:
                self._newest = (time.monotonic(), picture)
                self._new.notify_all()

    def read(self, after=0.0, timeout=3.0):
        """(seconds, picture) of one taken later than `after`; None when there is none. A film goes on at its own pace: its
        seconds are the film's."""
        if callable(self.source):
            return time.monotonic(), _decoded(self.source())
        if self.film:
            rate = self._cap.get(5) or 30.0
            for _ in range(max(1, round(rate / OFTEN["body"]))):
                ok, picture = self._cap.read()
                if not ok:
                    return None
            return self._cap.get(1) / rate, picture
        with self._new:
            self._new.wait_for(lambda: self._over or (self._newest and self._newest[0] > after), timeout)
            return self._newest if self._newest and self._newest[0] > after else None

    def close(self):
        self._over = True
        if self._pi:
            self._pi.stop()
            self._pi.close()
        if self._cap:
            time.sleep(0.05)  # its thread leaves first
            self._cap.release()
        self._cap = self._pi = None


def _on_a_ribbon():
    """A Raspberry Pi with a camera of its own: OpenCV doesn't see it there."""
    try:
        from picamera2 import Picamera2

        return bool(Picamera2.global_camera_info())
    except Exception:  # another computer, or one with no camera
        return False


def _decoded(picture):
    if isinstance(picture, (bytes, bytearray, memoryview)):
        import cv2
        import numpy

        return cv2.imdecode(numpy.frombuffer(bytes(picture), numpy.uint8), cv2.IMREAD_COLOR)
    return picture


def jpeg(picture, width=1024):
    """One photo to send."""
    import cv2

    if picture.shape[1] > width:
        picture = cv2.resize(picture, (width, round(picture.shape[0] * width / picture.shape[1])), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


# ── One kind of look each ────────────────────────────────────────────────────────────────────────────────────────


class _Task:
    """One of MediaPipe's models. `way`: "processor", or "graphics": the board's graphics chip."""

    still = False  # each picture by itself, or as the next one of a film

    def __init__(self, maker, options, name, way, **more):
        import mediapipe as mp
        from mediapipe.tasks import python as tasks
        from mediapipe.tasks.python import vision

        delegate = tasks.BaseOptions.Delegate.GPU if way == "graphics" else tasks.BaseOptions.Delegate.CPU
        with open(model(name), "rb") as file:  # as bytes: a folder's name with an accent opens nothing on some systems
            base = tasks.BaseOptions(model_asset_buffer=file.read(), delegate=delegate)
        self._mp, self._at = mp, -1
        mode = vision.RunningMode.IMAGE if self.still else vision.RunningMode.VIDEO
        self._task = getattr(vision, maker).create_from_options(getattr(vision, options)(base_options=base, running_mode=mode, **more))
        look = "recognize" if maker == "GestureRecognizer" else "detect"
        self._look = getattr(self._task, look if self.still else f"{look}_for_video")

    def see(self, picture, at):
        picture = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=picture)
        if self.still:
            return self._look(picture)
        self._at = max(self._at + 1, int(at * 1000))  # it takes no picture that is older than the last one
        return self._look(picture, self._at)

    def close(self):
        self._task.close()


class Body(_Task):
    def __init__(self, way="processor", size="full"):
        super().__init__("PoseLandmarker", "PoseLandmarkerOptions", "body" if size == "full" else "body-lite", way, num_poses=1)
        self._past = collections.deque()

    def look(self, picture, at):
        seen = self.see(picture, at)
        if not seen.pose_landmarks:
            self._past.clear()
            return {}
        height, width = picture.shape[:2]
        flat = [(point.x * width / height, point.y, point.visibility) for point in seen.pose_landmarks[0]]
        return {**measures([(p.x, p.y, p.z, p.visibility) for p in seen.pose_world_landmarks[0]], flat, width / height), **self._moves(flat, at)}

    def _moves(self, flat, at):
        """What takes time to see: how much it moves, and whether it rises."""
        shoulders = max(0.02, math.dist(flat[11][:2], flat[12][:2]), math.dist(_middle(flat[11], flat[12]), _middle(flat[23], flat[24])) * 0.6)
        self._past.append((at, flat, shoulders))
        while at - self._past[0][0] > 4:
            self._past.popleft()
        recent = [one for one in self._past if at - one[0] <= 2]
        went = sum(statistics.fmean(math.dist(a[1][i][:2], b[1][i][:2]) for i in (0, 11, 12, 15, 16, 27, 28)) for a, b in zip(recent, recent[1:]))
        seconds = recent[-1][0] - recent[0][0]
        high = [_middle(one[1][23], one[1][24])[1] for one in self._past]
        tall = max(0.05, max(p[1] for p in flat) - min(p[1] for p in flat))
        return {"moves": went / shoulders / seconds if seconds > 0.4 else None, "rise": (statistics.median(high) - high[-1]) / tall}


def measures(real, flat, wide=1.0):
    """The body's numbers, from its 33 points: `real` in metres (x, y down, z, how well it is seen), `flat` in the picture."""
    out = {}

    def angle(a, b, c):
        if min(real[a][3], real[b][3], real[c][3]) < SURE:
            return None
        one, two = [real[a][i] - real[b][i] for i in range(3)], [real[c][i] - real[b][i] for i in range(3)]
        return _between(one, two)

    for name, points in {"knee": (23, 25, 27), "hip": (11, 23, 25), "elbow": (11, 13, 15), "shoulder": (13, 11, 23)}.items():
        left, right = angle(*points), angle(*(point + 1 for point in points))
        both = [side for side in (left, right) if side is not None]
        out[name], out[f"left_{name}"], out[f"right_{name}"] = statistics.fmean(both) if both else None, left, right
    chest, hips, ears = (_middle3(real[a], real[a + 1]) for a in (11, 23, 7))
    trunk = min(real[11][3], real[12][3], real[23][3], real[24][3]) >= SURE
    wide_shoulders = max(0.05, math.dist(real[11][:3], real[12][:3]))
    up = [chest[i] - hips[i] for i in range(3)]
    out["back"] = _between(up, (0, -1, 0)) if trunk else None
    out["neck"] = _between([ears[i] - chest[i] for i in range(3)], [-v for v in up]) if trunk and max(real[7][3], real[8][3]) >= SURE else None
    hands = [hand for hand in (15, 16) if real[hand][3] >= SURE]
    out["hands_up"] = sum(flat[hand][1] < flat[0][1] for hand in hands)
    out["hands_apart"] = math.dist(real[15][:3], real[16][:3]) / wide_shoulders if len(hands) == 2 else None
    out["feet_apart"] = math.dist(real[27][:3], real[28][:3]) / wide_shoulders if min(real[27][3], real[28][3]) >= SURE else None
    mouth = _middle3(real[9], real[10])
    near = [math.dist(real[tip][:3], mouth) / wide_shoulders for tip in (17, 18, 19, 20, 21, 22) if real[tip][3] >= SURE]
    out["hand_to_mouth"] = min(near) if near else None
    middle = _middle(flat[23], flat[24]) if trunk else flat[0]
    seen = [point for point in flat if point[2] >= SURE] or flat
    out["x"], out["y"] = min(1.0, max(0.0, middle[0] / wide)), min(1.0, max(0.0, middle[1]))
    out["size"] = min(1.0, max(max(p[1] for p in seen) - min(p[1] for p in seen), (max(p[0] for p in seen) - min(p[0] for p in seen)) / wide))
    return out


class _Near(_Task):
    """Faces and hands. These models see them within two metres: further away, they are too small in the picture. When the
    whole picture shows none, it looks where a body has its head and its hands, larger; and it stays there while it finds
    one."""

    still = True
    LOST = 3      # looks without it, before it looks at everything again
    REST = 0.4    # seconds between two looks for a body, once nobody is there

    def __init__(self, *given, **more):
        super().__init__(*given, **more)
        self._part, self._missed, self._body, self._due, self._turn = None, 0, None, 0.0, 0

    def look(self, picture, at, large=None):
        """`large`: the same picture as the camera gave it (blue, green, red), to look closer."""
        if self._part is None:
            out = self.read(self.see(picture, at))
            if self.found(out) or large is None or at < self._due:
                return out
            self._part = self._where(picture, at)
            if self._part is None:
                self._due = at + self.REST
                return out
        left, top, right, bottom = self._part
        height, width = large.shape[:2]
        out = self.read(self.see(_small(large[int(top * height):int(bottom * height), int(left * width):int(right * width)].copy()), at))
        if not self.found(out):
            self._missed += 1
            if self._missed >= self.LOST or not self._stays:
                self._part, self._missed = None, 0
            return out
        self._missed, self._stays = 0, True
        wide, tall = right - left, bottom - top
        out["x"], out["y"] = left + out["x"] * wide, top + out["y"] * tall
        if "size" in out:
            out["size"] *= tall
        # It goes with it, as large as before.
        middle = (min(1 - wide / 2, max(wide / 2, out["x"])), min(1 - tall / 2, max(tall / 2, out["y"])))
        self._part = (middle[0] - wide / 2, middle[1] - tall / 2, middle[0] + wide / 2, middle[1] + tall / 2)
        return out

    _stays = False

    def _where(self, picture, at):
        if self._body is None:
            self._body = Body("processor", "lite")
        seen = self._body.see(picture, at)
        self._stays = False
        if not seen.pose_landmarks:
            return None
        height, width = picture.shape[:2]
        points = [(p.x * width, p.y * height, p.visibility) for p in seen.pose_landmarks[0]]
        head = max(math.dist(points[0][:2], _middle(points[11], points[12])), math.dist(points[11][:2], points[12][:2]) * 0.6, height * 0.04)
        self._turn += 1
        at_x, at_y, half = self.around(points, head)
        half = min(half, width / 2, height / 2)
        at_x, at_y = min(width - half, max(half, at_x)), min(height - half, max(half, at_y))
        return (at_x - half) / width, (at_y - half) / height, (at_x + half) / width, (at_y + half) / height

    def close(self):
        super().close()
        if self._body:
            self._body.close()


class Hand(_Near):
    """Near hands in the whole picture; those of someone further away one after the other, each where its wrist is."""

    NEAR, KEPT = 0.15, 0.7   # as tall as this in the picture it is near; seconds a hand counts while it looks at the other

    def __init__(self, way="processor"):
        super().__init__("GestureRecognizer", "GestureRecognizerOptions", "hand", way, num_hands=2)
        self._hands, self._near = {}, True

    def look(self, picture, at, large=None):
        self._turn += 1
        side = "all" if self._near or large is None or at < self._due or self._turn % 4 == 0 else self._turn % 2
        if side == "all":
            out = self.read(self.see(picture, at))
            self._near = out.pop("tall") >= self.NEAR or large is None
            if self._near:
                self._hands = {}
                return out
        else:
            self._side = side
            part = self._where(picture, at)
            if part is None:
                self._hands, self._due = {}, at + self.REST
                return self.read(None)
            left, top, right, bottom = part
            height, width = large.shape[:2]
            out = self.read(self.see(_small(large[int(top * height):int(bottom * height), int(left * width):int(right * width)].copy()), at))
            out.pop("tall")
            if out["hands"]:
                out["x"], out["y"] = left + out["x"] * (right - left), top + out["y"] * (bottom - top)
        self._hands[side] = (at, out)
        seen = {one: hand for one, (when, hand) in self._hands.items() if at - when <= self.KEPT}
        single = [seen[one] for one in (0, 1) if one in seen and not (one == 1 and self._together)]
        if not single or sum(one["hands"] for one in single) < seen.get("all", out)["hands"]:
            single = [seen.get("all", out)]
        best = max(single, key=lambda one: max(one[name] for name in HANDS.values()))
        return {**best, **{name: max(one[name] for one in single) for name in HANDS.values()}, "hands": min(2, sum(one["hands"] for one in single)), "fingers": sum(one["fingers"] for one in single)}

    _side, _together = 0, False

    def around(self, points, head):
        half = head * 1.4
        both = [(wrist[0] + (wrist[0] - elbow[0]) * 0.35, wrist[1] + (wrist[1] - elbow[1]) * 0.35) for wrist, elbow in ((points[15], points[13]), (points[16], points[14]))]
        self._together = math.dist(*both) < half * 1.2  # one look sees both
        if self._together:
            self._hands.pop(1, None)
            return (both[0][0] + both[1][0]) / 2, (both[0][1] + both[1][1]) / 2, half * 1.4
        return (*both[self._side], half)

    def read(self, seen):
        out = {name: 0.0 for name in HANDS.values()}
        out["hands"] = out["fingers"] = out["tall"] = 0
        if seen is None or not seen.hand_landmarks:
            return out
        for hand in seen.gestures:
            for sign in hand:
                if sign.category_name in HANDS:
                    out[HANDS[sign.category_name]] = max(out[HANDS[sign.category_name]], sign.score)
        out["hands"] = len(seen.hand_landmarks)
        out["fingers"] = sum(fingers([(p.x, p.y, p.z) for p in hand]) for hand in seen.hand_world_landmarks)
        tall = [max(p.y for p in hand) - min(p.y for p in hand) for hand in seen.hand_landmarks]
        out["tall"] = max(tall)
        nearest = seen.hand_landmarks[tall.index(max(tall))]
        out["x"], out["y"] = statistics.fmean(p.x for p in nearest), statistics.fmean(p.y for p in nearest)
        return out


def fingers(points):
    """How many are up, from the 21 points of a hand: a finger that is up has its tip farther from the wrist than its middle."""
    far = lambda a, b: math.dist(points[a], points[b])
    up = sum(far(tip, 0) > far(tip - 2, 0) * 1.12 for tip in (8, 12, 16, 20))
    return up + (far(4, 17) > far(3, 17) * 1.08 and far(4, 5) > far(2, 5) * 0.75)


class Face(_Near):
    def __init__(self, way="processor"):
        super().__init__("FaceLandmarker", "FaceLandmarkerOptions", "face", way, num_faces=2, output_face_blendshapes=True, output_facial_transformation_matrixes=True)

    def found(self, out):
        return out["faces"] > 0

    def around(self, points, head):
        x, y = _middle(points[7], points[8])
        return x, y, head * 1.5

    def read(self, seen):
        if not seen.face_landmarks:
            return {"faces": 0}
        tall = [max(p.y for p in face) - min(p.y for p in face) for face in seen.face_landmarks]
        nearest = tall.index(max(tall))
        shows = {one.category_name: one.score for one in seen.face_blendshapes[nearest]}
        both = lambda name: (shows.get(f"{name}Left", 0) + shows.get(f"{name}Right", 0)) / 2
        turn = seen.facial_transformation_matrixes[nearest]
        return {
            "faces": len(tall), "eyes_closed": both("eyeBlink"), "smile": both("mouthSmile"), "mouth_open": shows.get("jawOpen", 0.0),
            "eyebrows_up": max(shows.get("browInnerUp", 0.0), both("browOuterUp")),
            "turned": math.degrees(math.atan2(turn[0][2], turn[2][2])), "nods": math.degrees(math.asin(max(-1.0, min(1.0, turn[1][2])))),
            "tilted": math.degrees(math.atan2(turn[1][0], turn[1][1])), "away": math.degrees(math.acos(max(-1.0, min(1.0, turn[2][2])))),
            "x": statistics.fmean(p.x for p in seen.face_landmarks[nearest]), "y": statistics.fmean(p.y for p in seen.face_landmarks[nearest]), "size": tall[nearest],
        }


class _Things:
    """How many of each, steady: a look that misses a cup, or is less sure of it, doesn't take it away."""

    def __init__(self):
        self._past, self._there = collections.deque(maxlen=3), {}

    def counted(self, found):
        """`found`: (name, how sure, x, y, size) of each."""
        sure, still = collections.Counter(one[0] for one in found if one[1] >= THING_SURE), collections.Counter(one[0] for one in found)
        self._past.append({name: min(still[name], max(sure[name], self._there.get(name, 0))) for name in still})
        self._there = {name: int(statistics.median_low([look.get(name, 0) for look in self._past])) for name in {name for look in self._past for name in look}}
        out = dict(self._there)
        for name, _, x, y, size in sorted(found, key=lambda one: one[4]):  # the largest one stays
            if out.get(name):
                out[f"{name}.x"], out[f"{name}.y"], out[f"{name}.size"] = x, y, size
        return out


class Thing(_Things):
    """80 things. The processor looks with a small model; a chip made for it with a stronger one: NVIDIA's, Apple's, Intel's,
    Qualcomm's, AMD's… `way` is then how ONNX Runtime calls the chip's door: "CUDA", "Tensorrt", "CoreML", "Dml", "OpenVINO",
    "QNN", "MIGraphX"."""

    def __init__(self, way="processor"):
        import numpy
        import onnxruntime

        chip = way not in ("", "processor")
        if chip and hasattr(onnxruntime, "preload_dlls"):  # NVIDIA's libraries, when they came with pip
            onnxruntime.preload_dlls()
        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")  # between two looks, the processor rests
        provider = f"{way}ExecutionProvider" if chip else "CPUExecutionProvider"
        try:
            self._net = onnxruntime.InferenceSession(model("thing-fast" if chip else "thing"), options, providers=[provider], enable_fallback=0)
        except Exception as error:
            raise RuntimeError(_why(error)) from error
        if provider not in self._net.get_providers():
            raise RuntimeError(_why(None))
        given = self._net.get_inputs()[0]
        self._given, self._side, self._names = given.name, given.shape[2], _names()
        # Its answers come in three grids, fine to coarse: where each one looks, and how large its squares are.
        grids = [(numpy.stack(numpy.meshgrid(numpy.arange(self._side // step), numpy.arange(self._side // step)), -1).reshape(-1, 2), step) for step in (8, 16, 32)]
        self._where = numpy.concatenate([grid for grid, _ in grids]).astype(numpy.float32)
        self._step = numpy.concatenate([numpy.full((len(grid), 1), step, numpy.float32) for grid, step in grids])
        super().__init__()

    def look(self, picture, at):
        import cv2
        import numpy

        height, width = picture.shape[:2]
        scale = self._side / max(height, width)
        small = cv2.resize(picture, (max(1, int(width * scale)), max(1, int(height * scale))))
        ready = numpy.full((self._side, self._side, 3), 114, numpy.float32)
        ready[: small.shape[0], : small.shape[1]] = small
        out = self._net.run(None, {self._given: ready.transpose(2, 0, 1)[None]})[0][0]
        sure = out[:, 4:5] * out[:, 5:]
        some = numpy.flatnonzero(sure.max(1) >= STILL_SURE)
        best, which = sure[some].max(1), sure[some].argmax(1)
        size = numpy.exp(out[some, 2:4]) * self._step[some] / scale
        corner = (out[some, :2] + self._where[some]) * self._step[some] / scale - size / 2
        found = []
        # The same thing found twice: the surer one stays.
        for i in cv2.dnn.NMSBoxesBatched(numpy.hstack([corner, size]).tolist(), best.tolist(), which.tolist(), STILL_SURE, 0.45) if len(some) else ():
            (x, y), (w, h) = corner[i].tolist(), size[i].tolist()
            found.append((self._names[which[i]], float(best[i]), (x + w / 2) / width, (y + h / 2) / height, max(w / width, h / height)))
        return self.counted(found)

    def close(self):
        self._net = None


def _names():
    from .senses import signals

    return signals()["eyes"]["thing"]["names"]


def _why(error):
    """Why a chip isn't used, and what to do about it."""
    said = str(error or "")
    if "no CUDA-capable device" in said or "No devices detected" in said:
        return "this computer has none that is switched on"
    if error is None or "LoadLibrary" in said or "cannot open shared object" in said or "Please install TensorRT" in said:
        return 'its libraries aren\'t here. NVIDIA on a PC: pip install "onnxruntime-gpu[cuda,cudnn]"; on a Jetson they come with JetPack'
    return said.strip().splitlines()[0][:200]


def chips():
    """The doors to a graphics or an AI chip that ONNX Runtime has here."""
    try:
        import onnxruntime
    except ImportError:
        return []
    return [name[: -len("ExecutionProvider")] for name in onnxruntime.get_available_providers() if name not in ("CPUExecutionProvider", "AzureExecutionProvider")]


def looker(kind, way="", size="full"):
    """`way`: "processor", "graphics", or one of chips()."""
    way = way or "processor"
    if kind == "body":
        return Body(way, size)
    if kind == "thing":
        return Thing(way)
    return {"hand": Hand, "face": Face}[kind](way)


# ── The eyes ─────────────────────────────────────────────────────────────────────────────────────────────────────


class Eyes:
    """Looks for what is wanted, and nothing else: with nothing to notice, the camera is off. `ways`: the quickest way for
    each kind on this board (`chrysty senses` finds it). `seen(kind, signals, seconds)`: hears each look."""

    def __init__(self, source, ways, seen, log):
        self.source, self._ways, self._seen, self._log = source, ways, seen, log
        self._wanted, self._change, self._over = frozenset(), threading.Condition(), False
        self._camera, self._using, self._newest = None, threading.RLock(), None
        self._thread = None
        self.spent = {}  # how long a look takes, in milliseconds

    def want(self, kinds):
        with self._change:
            self._wanted = frozenset(kinds)
            self._change.notify_all()
        if kinds and self._thread is None:
            self._thread = threading.Thread(target=self._run, name="chrysty-eyes", daemon=True)
            self._thread.start()

    def photo(self):
        """One photo, now: from the picture it looks at, or the camera opens for it."""
        with self._using:
            taken = self._newest if self._camera else None
        if taken is None or time.monotonic() - taken[0] > 1:
            camera = Camera(self.source).open()
            try:
                began = time.monotonic()
                taken = camera.read()
                while taken and not callable(self.source) and not camera.film and time.monotonic() - began < 0.7:  # the first ones are dark
                    taken = camera.read(taken[0]) or taken
            finally:
                camera.close()
        return jpeg(taken[1]) if taken and taken[1] is not None else None

    def close(self):
        with self._change:
            self._over = True
            self._change.notify_all()
        if self._thread:
            self._thread.join(timeout=3)

    def _run(self):
        lookers, due, trouble = {}, {}, ""
        at = 0.0
        while True:
            with self._change:
                if not self._wanted or self._over:
                    self._sleep()
                self._change.wait_for(lambda: self._wanted or self._over)
                wanted = self._wanted
            if self._over:
                for one in lookers.values():
                    one.close()
                return
            for kind in [kind for kind in lookers if kind not in wanted]:
                lookers.pop(kind).close()
            try:
                for kind in wanted - set(lookers):
                    lookers[kind], due[kind] = self._begin(kind), 0.0
                with self._using:
                    if self._camera is None:
                        self._camera = Camera(self.source).open()
                taken = self._camera.read(at)
                if taken is None or taken[1] is None:
                    if self._camera.film:
                        self._log("the film is over")
                        self.want(())
                        continue
                    raise ValueError("the camera gives no picture")
                at, picture = taken
                with self._using:
                    self._newest = (time.monotonic(), picture)
                small = _small(picture)
                for kind, one in lookers.items():
                    if at < due[kind]:
                        continue
                    began = time.perf_counter()
                    signals = one.look(small, at, picture) if isinstance(one, _Near) else one.look(small, at)
                    took = time.perf_counter() - began
                    self.spent[kind] = self.spent.get(kind, took * 1000) * 0.9 + took * 100
                    due[kind] = at + 1 / OFTEN[kind] * 0.9
                    self._seen(kind, signals, at)
                trouble = ""
            except Exception as error:  # a camera unplugged, a model that can't be loaded: said once, and tried again
                if str(error) != trouble:
                    trouble = str(error)
                    self._log(f"its eyes: {plain(error)}")
                self._sleep()
                with self._change:
                    self._change.wait_for(lambda: self._over, 3)

    def _begin(self, kind):
        found = self._ways.get(kind) or {}
        try:
            return looker(kind, found.get("way", ""), found.get("size", "full"))
        except Exception as error:
            if found.get("way", "processor") == "processor":
                raise
            self._log(f"its eyes: {found['way']} didn't start ({error}), the processor does it")
            return looker(kind, "processor", found.get("size", "full"))

    def _sleep(self):
        with self._using:
            if self._camera:
                self._camera.close()
            self._camera = self._newest = None


def _small(picture):
    """In the width it is looked at, red first."""
    import cv2

    height, width = picture.shape[:2]
    if width > WIDTH:
        picture = cv2.resize(picture, (WIDTH, round(height * WIDTH / width)), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)


def _between(one, two):
    lengths = math.hypot(*one) * math.hypot(*two)
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(one, two)) / lengths)))) if lengths else None


def _middle(a, b):
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def _middle3(a, b):
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
