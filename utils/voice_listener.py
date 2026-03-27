# voice_listener.py — Profile-aware, VAD-gated, hot-reloadable

import os
import gc
import sys
import threading
import queue
import collections
import time
import pyautogui
import sounddevice as sd
import sherpa_onnx
import numpy as np
from utils.profile_store import Profile, ProfileStore, DEFAULT_KWS_CONFIG

def _base_dir():
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_DIR = os.path.join(_base_dir(), "model")
KEYWORDS_FILE = os.path.join(MODEL_DIR, "keywords_invoker.txt")
MIN_INTERVAL = 0.1
pyautogui.PAUSE = 0.1


def long_press(key, duration=0.5):
    pyautogui.keyDown(key)
    time.sleep(duration)
    pyautogui.keyUp(key)


class VoiceListener:
    def __init__(self, on_trigger=None, on_status=None, profile=None, on_vad_state=None, device=None):
        self.on_trigger = on_trigger or (lambda *args: None)
        self.on_status = on_status or (lambda x: None)
        self.on_vad_state = on_vad_state or (lambda x: None)
        self.profile = profile
        self.skill_queue = collections.deque()
        self._skill_ready = threading.Condition()
        self.audio_queue = queue.Queue(maxsize=32)
        self.executor_thread = None
        self.processor_thread = None
        self.is_running = False
        self.min_interval = MIN_INTERVAL
        self.kws = None
        self.stream = None
        self._last_trigger_time = 0
        self._last_vad_state = None
        self.INVOKER_MACROS = None
        self._sample_rate = 16000
        self._input_blocksize = 512
        self._device = device

        # Execution mode: "queue" | "latest" | "dedup" | "instant"
        self.execution_mode = "queue"
        self._interrupt = threading.Event()
        self._current_skill = None
        self._skill_lock = threading.Lock()
        self._held_modifiers: list[str] = []
        self._vad_hangover_until = 0.0

        # AGC parameters
        self.target_volume = 0.3
        self.min_gain = 1.0
        self.max_gain = 15.0
        self.smoothing_factor = 0.1
        self.current_gain = 1.0

        # VAD
        self.vad_detector = None
        self.vad_enabled = False

        # Hot-reload support
        self._profile_store = None
        self._reload_event = threading.Event()
        self._reload_lock = threading.Lock()
        self._pending_profile = None
        self._restart_input_event = threading.Event()

    def _resolve_profile(self):
        store = ProfileStore()

        if self.profile is not None and isinstance(self.profile, Profile):
            return self.profile, store

        if "default" in store.list_profiles():
            return store.load_profile("default"), store

        return store.migrate_legacy("./utils/skills.json", KEYWORDS_FILE), store

    def _model_path(self, filename):
        if os.path.isabs(filename):
            return filename
        return os.path.join(MODEL_DIR, filename)

    def _build_runtime(self, profile, store):
        kws_cfg = dict(DEFAULT_KWS_CONFIG)
        kws_cfg.update(profile.kws or {})
        sample_rate = kws_cfg.get("sample_rate", 16000)
        blocksize = kws_cfg.get("blocksize", 512)

        store.build_keywords_file(profile, KEYWORDS_FILE)

        keyword_spotter = sherpa_onnx.KeywordSpotter(
            encoder=self._model_path(
                kws_cfg.get("encoder", "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
            ),
            decoder=self._model_path(
                kws_cfg.get("decoder", "decoder-epoch-12-avg-2-chunk-16-left-64.onnx")
            ),
            joiner=self._model_path(
                kws_cfg.get("joiner", "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
            ),
            tokens=f"{MODEL_DIR}/tokens.txt",
            keywords_file=KEYWORDS_FILE,
            num_threads=kws_cfg.get("num_threads", 4),
            sample_rate=sample_rate,
            feature_dim=kws_cfg.get("feature_dim", 80),
            max_active_paths=kws_cfg.get("max_active_paths", 4),
            num_trailing_blanks=kws_cfg.get("num_trailing_blanks", 1),
            keywords_score=kws_cfg.get("keywords_score", 1.5),
            keywords_threshold=kws_cfg.get("keywords_threshold", 0.2),
        )

        vad_detector = None
        vad_enabled = False
        vad_cfg = profile.vad or {}
        if vad_cfg.get("enabled", False):
            try:
                config = sherpa_onnx.VadModelConfig()
                config.silero_vad.model = self._model_path("silero_vad.onnx")
                config.silero_vad.threshold = vad_cfg.get("threshold", 0.5)
                config.silero_vad.min_silence_duration = vad_cfg.get("min_silence_duration", 0.25)
                config.silero_vad.min_speech_duration = vad_cfg.get("min_speech_duration", 0.1)
                config.sample_rate = sample_rate
                vad_detector = sherpa_onnx.VoiceActivityDetector(
                    config, buffer_size_in_seconds=30
                )
                vad_enabled = True
            except Exception:
                vad_detector = None
                vad_enabled = False

        return {
            "min_interval": kws_cfg.get("min_interval", MIN_INTERVAL),
            "macros": store.build_macros_dict(profile),
            "sample_rate": sample_rate,
            "blocksize": blocksize,
            "target_volume": kws_cfg.get("target_volume", DEFAULT_KWS_CONFIG["target_volume"]),
            "max_gain": kws_cfg.get("max_gain", DEFAULT_KWS_CONFIG["max_gain"]),
            "kws": keyword_spotter,
            "stream": keyword_spotter.create_stream(),
            "vad_detector": vad_detector,
            "vad_enabled": vad_enabled,
        }

    def _cleanup_runtime_objects(self):
        for attr in ("kws", "stream", "vad_detector"):
            try:
                delattr(self, attr)
            except AttributeError:
                pass
        gc.collect()
        self.kws = None
        self.stream = None
        self.vad_detector = None
        self.vad_enabled = False

    def _describe_audio_error(self, exc):
        msg = str(exc).strip() or exc.__class__.__name__
        lower = msg.lower()

        try:
            inputs = [d for d in sd.query_devices() if d.get("max_input_channels", 0) > 0]
        except Exception:
            inputs = None

        invalid_device = False
        if self._device is not None:
            try:
                sd.query_devices(self._device, "input")
            except Exception:
                invalid_device = True

        if invalid_device or inputs == []:
            return "No microphone found. Connect a microphone or select a valid input device."
        if any(k in lower for k in ("exclusive mode", "audclnt_e_device_in_use", "audclnt_e_exclusive_mode_not_allowed")):
            return "Microphone is in use by another application (exclusive mode). Close the other app or disable exclusive mode in Windows Sound settings."
        if any(k in lower for k in ("sample rate", "samplerate", "invalid sample rate", "unsupported sample rate")):
            return "Sample rate not supported by this device. Try a different microphone or change the Windows input format."
        return f"General audio error: {msg}"

    def _apply_runtime(self, profile, runtime):
        prev_audio_cfg = (self._sample_rate, self._input_blocksize)
        self._cleanup_runtime_objects()

        self.profile = profile
        self.min_interval = runtime["min_interval"]
        self.INVOKER_MACROS = runtime["macros"]
        self._sample_rate = runtime["sample_rate"]
        self._input_blocksize = runtime["blocksize"]
        self.target_volume = runtime["target_volume"]
        self.max_gain = runtime["max_gain"]
        self.current_gain = 1.0
        self.kws = runtime["kws"]
        self.stream = runtime["stream"]
        self.vad_detector = runtime["vad_detector"]
        self.vad_enabled = runtime["vad_enabled"]
        self._last_trigger_time = 0
        self._last_vad_state = None
        self._emit_vad_state(False)

        return prev_audio_cfg != (self._sample_rate, self._input_blocksize)

    def _emit_vad_state(self, is_speech):
        if self._last_vad_state == is_speech:
            return
        self._last_vad_state = is_speech
        self.on_vad_state(is_speech)

    def start(self):
        if self.is_running:
            return

        self.is_running = True
        try:
            self.on_status("starting")

            profile, store = self._resolve_profile()
            self._profile_store = store
            runtime = self._build_runtime(profile, store)
            self._apply_runtime(profile, runtime)
            self._restart_input_event.clear()

            self.executor_thread = threading.Thread(target=self._execute_skills, daemon=True)
            self.processor_thread = threading.Thread(target=self._process_audio, daemon=True)
            self.executor_thread.start()
            self.processor_thread.start()

            self.on_status("listening")

            while self.is_running:
                try:
                    with sd.InputStream(
                        channels=1,
                        samplerate=self._sample_rate,
                        device=self._device,
                        dtype='float32',
                        blocksize=self._input_blocksize,
                        callback=self._audio_callback,
                    ):
                        while self.is_running:
                            if self._restart_input_event.is_set():
                                self._restart_input_event.clear()
                                break
                            time.sleep(0.01)
                except sd.PortAudioError as exc:
                    self.on_status(f"error: {self._describe_audio_error(exc)}")
                    break
                except Exception as exc:
                    self.on_status(f"error: {self._describe_audio_error(exc)}")
                    break

                if not self.is_running:
                    break

        except Exception as e:
            self.on_status(f"error: {str(e)}")
        finally:
            self.is_running = False
            self._cleanup_runtime_objects()
            self.on_status("stopped")

    def _audio_callback(self, indata, frames, time_info, status):
        if not self.is_running:
            return
        samples = indata.flatten().astype('float32')
        try:
            self.audio_queue.put_nowait(samples.copy())
        except queue.Full:
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.audio_queue.put_nowait(samples.copy())
            except queue.Full:
                pass

    def _drain_audio_queue(self):
        while True:
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    # ── Execution mode helpers ──────────────────────────────────

    def _release_held_modifiers(self):
        while self._held_modifiers:
            try:
                pyautogui.keyUp(self._held_modifiers.pop())
            except Exception:
                pass

    def _check_interrupt(self):
        if self.execution_mode not in ("latest", "instant"):
            return False
        if not self._interrupt.is_set():
            return False
        self._release_held_modifiers()
        self._interrupt.clear()
        return True

    def _sleep_interruptible(self, seconds):
        end = time.time() + max(0.0, seconds)
        while True:
            remaining = end - time.time()
            if remaining <= 0:
                return True
            if self._check_interrupt():
                return False
            time.sleep(min(0.01, remaining))

    def _enqueue_skill(self, skill_name):
        with self._skill_lock:
            if self.execution_mode == "dedup":
                if skill_name == self._current_skill:
                    return False
                if self.skill_queue and self.skill_queue[-1] == skill_name:
                    return False

            if self.execution_mode in ("latest", "instant"):
                self.skill_queue.clear()
                if self._current_skill is not None:
                    self._interrupt.set()

            self.skill_queue.append(skill_name)

        with self._skill_ready:
            self._skill_ready.notify()
        return True

    _MOUSE_BUTTONS = {"left", "right", "middle"}

    def _execute_action(self, action):
        if isinstance(action, list):
            if not action:
                return True

            if action[0] == "double_click":
                if len(action) < 2:
                    return True
                key = action[1]
                if key in self._MOUSE_BUTTONS:
                    pyautogui.doubleClick(button=key)
                    return True
                pyautogui.press(key)
                if not self._sleep_interruptible(0.05):
                    return False
                pyautogui.keyDown(key)
                if not self._sleep_interruptible(0.05):
                    pyautogui.keyUp(key)
                    return False
                pyautogui.keyUp(key)
                return True

            if action[0] == "delay":
                if len(action) < 2:
                    return True
                try:
                    ms = max(0.0, float(action[1])) / 1000.0
                except (TypeError, ValueError):
                    return True
                return self._sleep_interruptible(ms)

            # combo keys
            modifiers = action[:-1]
            main_key = action[-1]
            for mod in modifiers:
                if self._check_interrupt():
                    return False
                pyautogui.keyDown(mod)
                self._held_modifiers.append(mod)
                if not self._sleep_interruptible(0.02):
                    return False
            if self._check_interrupt():
                return False
            if main_key in self._MOUSE_BUTTONS:
                pyautogui.click(button=main_key)
            else:
                pyautogui.press(main_key)
            if not self._sleep_interruptible(0.02):
                return False
            self._release_held_modifiers()
            return True

        # single key
        if self._check_interrupt():
            return False
        key = str(action)
        if key in self._MOUSE_BUTTONS:
            pyautogui.click(button=key)
        else:
            pyautogui.press(key)
        return True

    # ────────────────────────────────────────────────────────────

    def _reload_pending_profile(self):
        if not self._reload_event.is_set():
            return

        with self._reload_lock:
            profile = self._pending_profile
            self._pending_profile = None
            self._reload_event.clear()

        if profile is None:
            return

        store = self._profile_store or ProfileStore()
        try:
            runtime = self._build_runtime(profile, store)
        except Exception as e:
            self.on_status(f"reload_failed: {str(e)}")
            return

        should_restart = self._apply_runtime(profile, runtime)
        self._drain_audio_queue()

        if should_restart:
            self._restart_input_event.set()

    def _vad_is_speech(self, samples):
        if not self.vad_enabled or self.vad_detector is None:
            return True

        try:
            self.vad_detector.accept_waveform(samples)
            is_speech = bool(self.vad_detector.is_speech())
        except Exception:
            self.vad_detector = None
            self.vad_enabled = False
            self._emit_vad_state(False)
            return True

        self._emit_vad_state(is_speech)
        return is_speech

    def _process_audio(self):
        while self.is_running:
            self._reload_pending_profile()

            try:
                samples = self.audio_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            chunk_received_at = time.time()
            kws = self.kws
            stream = self.stream
            sample_rate = self._sample_rate
            if kws is None or stream is None:
                continue
            if self._reload_event.is_set():
                continue

            # AGC
            rms = np.sqrt(np.mean(samples ** 2))
            if rms > 0.0001:
                ideal_gain = self.target_volume / rms
                clipped_gain = np.clip(ideal_gain, self.min_gain, self.max_gain)
                self.current_gain = (
                    self.current_gain * (1 - self.smoothing_factor)
                    + clipped_gain * self.smoothing_factor
                )
            else:
                self.current_gain = (
                    self.current_gain * (1 - self.smoothing_factor)
                    + 1.0 * self.smoothing_factor
                )

            samples = samples * self.current_gain
            samples = np.clip(samples, -1.0, 1.0)

            # VAD + KWS: always feed KWS, use hangover to catch trailing-blank results
            vad_speech = self._vad_is_speech(samples)
            now = time.time()
            if vad_speech:
                self._vad_hangover_until = now + 0.05
            vad_accept = vad_speech or now < self._vad_hangover_until

            try:
                stream.accept_waveform(sample_rate, samples)
                while kws.is_ready(stream):
                    kws.decode_stream(stream)
                result = kws.get_result(stream)
            except (RuntimeError, OSError):
                continue

            current_time = time.time()

            if (
                result
                and vad_accept
                and (current_time - self._last_trigger_time) >= self.min_interval
            ):
                self._last_trigger_time = current_time
                if self._enqueue_skill(result):
                    self.on_trigger(result, chunk_received_at)

    def _execute_skills(self):
        while self.is_running:
            with self._skill_lock:
                if not self.skill_queue:
                    self._current_skill = None
            if self._current_skill is None:
                with self._skill_ready:
                    self._skill_ready.wait(timeout=0.1)
                with self._skill_lock:
                    if not self.skill_queue:
                        continue
                    skill_name = self.skill_queue.popleft()
                    self._current_skill = skill_name
            else:
                with self._skill_lock:
                    skill_name = self._current_skill

            try:
                if skill_name not in self.INVOKER_MACROS:
                    continue

                for action in self.INVOKER_MACROS[skill_name]:
                    if self._check_interrupt():
                        break
                    if not self._execute_action(action):
                        break
            finally:
                self._release_held_modifiers()
                with self._skill_lock:
                    if self._current_skill == skill_name:
                        self._current_skill = None

    def reload_profile(self, new_profile):
        if isinstance(new_profile, str):
            store = self._profile_store or ProfileStore()
            profile = store.load_profile(new_profile)
        elif isinstance(new_profile, Profile):
            profile = new_profile
        else:
            return

        if not self.is_running:
            self.profile = profile
            return

        with self._reload_lock:
            self._pending_profile = profile
        self._reload_event.set()

    def stop(self):
        self.is_running = False
        self._reload_event.set()
        self._restart_input_event.set()
