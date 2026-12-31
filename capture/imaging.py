""" Imaging controller: owns the imaging camera and runs live view, auto/manual capture and calibration on its own thread. """
import datetime
import math
import queue
import threading
import time
from typing import Optional

from capture import guidance
from capture.auto_exposure import ProfileExposure
from capture.calibration import CalibrationError, CalibrationRun, check_start
from capture.detect import SATURATED, FixedSpots, detect, frame_is_lit, reduce_frame, star_width, wide_star
from capture.guidance import imaging_field_radius, target_in_field  # noqa: F401  (part of this module's interface)
from capture.imaging_camera import ImagingCamera
from capture.imaging_feedback import MIN_SOFT_ARCSEC, PictureFeedback, is_wide
from capture.image_store import ImageStore
from capture.pointing import SIDEREAL_DEG_PER_S, finder_pixel, pixel_scale
from capture.preview import Stack, enlarge, single_frame
from capture.profiles import PROFILES, profile_for, start_settings
from observation_context import ObservationContext

RECONNECT_INTERVAL_S = 2.0
IDLE_SLEEP_S = 0.1
START_EXPOSURE_US = 10_000.0
MAX_WAITING_SAVES = 4      # full frames in memory; capturing waits when more pile up


class SaveQueue:
    """ Writes images on its own thread, so live view isn't held up. Without a running thread it writes at once. """

    def __init__(self, write):
        self.write = write
        self.jobs = queue.Queue(maxsize=MAX_WAITING_SAVES)
        self.thread: Optional[threading.Thread] = None

    def start(self):
        self.thread = threading.Thread(target=self._run, name="imaging-save", daemon=True)
        self.thread.start()

    def _run(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            self.write(*job)

    def submit(self, *job):
        if self.thread is None:
            self.write(*job)
        else:
            self.jobs.put(job)

    def finish(self):
        """ Write everything that is waiting, then stop """
        if self.thread is not None:
            self.jobs.put(None)
            self.thread.join()
            self.thread = None


class ImagingController:

    def __init__(self, camera: ImagingCamera, ctx: ObservationContext, store: Optional[ImageStore] = None,
                 reconnect_interval: float = RECONNECT_INTERVAL_S, idle_sleep: float = IDLE_SLEEP_S, settings=None):
        """ settings: config.SettingsStore that keeps the calibration (None: not kept) """
        self.camera = camera
        self.ctx = ctx
        self.state = ctx.imaging_state
        self.store = store or ImageStore()
        self.settings = settings
        self.reconnect_interval = reconnect_interval
        self.idle_sleep = idle_sleep
        self.last_connect_attempt = 0.0
        self.running = False

        self.saves = SaveQueue(self._write)
        self.exposure = ProfileExposure()
        self.stack = Stack()
        self.fixed_spots = FixedSpots()
        self.feedback = PictureFeedback()
        self.run_calibration: Optional[CalibrationRun] = None
        self.target_revision = ctx.target_state.revision
        self.active_profile: Optional[str] = None
        self.was_live = False

        self.camera.configure(max(START_EXPOSURE_US, camera.limits.min_exposure_us), camera.limits.min_gain)
        self._publish_settings()

    # ---------- camera ----------
    def _publish_settings(self):
        self.state.exposure_us = self.camera.exposure_us
        self.state.gain = self.camera.gain
        self.state.limits = self.camera.limits

    def _configure(self, exposure_us: float, gain: float):
        if (exposure_us, gain) != (self.camera.exposure_us, self.camera.gain):
            self.camera.configure(exposure_us, gain)
            self._publish_settings()

    def _set_disconnected(self):
        self.camera.close()
        self.state.connected = False
        self.state.preview = self.state.detection = None
        self._reset_feedback()
        self.fixed_spots = FixedSpots()
        self.stack.restart(None)
        self._end_calibration("Calibration failed: camera lost")

    def _ensure_connected(self) -> bool:
        if self.state.connected and self.camera.is_connected():
            return True
        if self.state.connected:
            print("Imaging camera disconnected")
            self._set_disconnected()
        now = time.monotonic()
        if now - self.last_connect_attempt >= self.reconnect_interval:
            self.last_connect_attempt = now
            if self.camera.connect():
                print("Imaging camera connected")
                self.state.connected = True
                self.active_profile = None   # the limits may be different now
                self._publish_settings()
        return self.state.connected

    # ---------- target and profile ----------
    def _follow_target(self):
        """ A different target ends the user's choices and everything seen so far """
        target = self.ctx.target_state
        if target.revision != self.target_revision:
            self.target_revision = target.revision
            self.state.clear_overrides()
            self.state.detection = self.state.preview = None
            self._reset_feedback()
            self.state.last_seen = 0.0
            self.state.live_since = time.time()
            self._end_calibration("Calibration stopped: new target")
        profile = PROFILES.get(self.state.profile_override) or profile_for(target.kind if target.has_target() else None)
        self.state.profile = profile.name
        return profile

    def _apply_profile(self, profile):
        """ Start settings of a new profile, and values fixed by the user """
        exposure, gain = self.camera.exposure_us, self.camera.gain
        if profile.name != self.active_profile:
            self.active_profile = profile.name
            self.exposure.reset()
            exposure, gain = start_settings(profile, self.camera.limits)
        limits = self.camera.limits
        if self.state.exposure_override is not None:
            exposure = limits.clamp_exposure(self.state.exposure_override)
        if self.state.gain_override is not None:
            gain = limits.clamp_gain(self.state.gain_override)
        self._configure(exposure, gain)

    # ---------- frames ----------
    def _reset_feedback(self):
        self.feedback.reset()
        self.state.set_feedback(None)

    def _judge(self, frame, reduced, exposed: float, found, seen):
        """ Warnings for the Imaging screen """
        state, target = self.state, self.ctx.target_state
        state.black = seen is None and not frame_is_lit(frame)
        expected = state.target_in_field and guidance.bright_target(self.ctx)
        star_seen, wide = False, None
        if target.has_target() and target.kind == "star" and not reduced.bright:
            star_seen, wide = self._star_focus(reduced, exposed, found, expected)
        state.set_feedback(self.feedback.add(exposed, state.black, expected, star_seen, wide))

    def _star_focus(self, reduced, exposed: float, found, expected: bool):
        """ (is the target star in this frame, is it out of focus or None if not measured) """
        arcsec = 3600 * pixel_scale(self.ctx.telescope_optics.focal_length)
        star = found if guidance.is_target(self.ctx, found) else None
        if star is not None:
            if star.peak >= SATURATED:
                return True, None         # wait for the automatic exposure
            width = star_width(reduced.gray, star)
            if width is not None:
                return True, is_wide(width, arcsec)
        soft = wide_star(reduced, exposed, self._spot_mask(reduced)) if expected else None
        if soft is None:
            return star is not None, None
        self.state.black = False
        if guidance.is_target(self.ctx, soft[0]) and soft[1] * arcsec > MIN_SOFT_ARCSEC:
            return True, True
        return star is not None, None

    def _spot_mask(self, reduced):
        mask = self.fixed_spots.mask
        return mask if mask is not None and mask.shape == reduced.flat.shape else None

    def _sky_px_per_s(self, now: float) -> float:
        """ How fast the sky moves over the sensor; 0 if unknown """
        pointing = self.ctx.telescope_state.pointing
        fix = pointing.fix
        if fix is None or not pointing.drift or fix.speed > 0 or now - fix.t > guidance.MAX_SOLVE_AGE_S:
            return 0.0
        return SIDEREAL_DEG_PER_S * math.cos(math.radians(fix.dec)) / pixel_scale(self.ctx.telescope_optics.focal_length)

    def _look_at(self, frame, exposed: float, profile):
        """ Find the object and update the picture on the screen; returns the detection in this frame """
        state, exposure_us, gain = self.state, self.camera.exposure_us, self.camera.gain
        reduced = reduce_frame(frame, large_object=profile.name == "moon" and frame_is_lit(frame))
        spots = self.fixed_spots
        found = detect(reduced, exposed, self._spot_mask(reduced))
        if spots.check(found, reduced.flat.shape, self._sky_px_per_s(exposed)):
            found = detect(reduced, exposed, spots.mask)

        preview, seen = single_frame(reduced, exposed, exposure_us, gain, faint=profile.stack), found
        stacking = profile.stack if state.stack_override is None else state.stack_override
        calibration = guidance.valid_calibration(self.ctx)
        if stacking and calibration is not None and self.ctx.target_state.has_target():
            self.stack.restart((self.target_revision, profile.name, exposure_us, gain, calibration))
            stacked = self._update_stack(reduced, found, exposed)
            if stacked is not None:
                preview, in_stack = stacked
                seen = found or in_stack
        else:
            self.stack.restart(None)

        state.preview = preview
        if seen is not None:
            state.last_seen = exposed
        target = next((d for d in (found, seen) if guidance.is_target(self.ctx, d)), None)
        state.detection = target
        if state.live_view:
            self._judge(frame, reduced, exposed, found, seen)
        return found

    def _update_stack(self, reduced, found, exposed: float):
        if not reduced.bright:
            self.stack.add(reduced, found, exposed, self.camera.exposure_us)

        def locate(t):
            return guidance.predicted_pixel(self.ctx, t)

        fix = self.ctx.telescope_state.pointing.fix
        if fix is not None:
            # Tracking mounts solve to the same place, so the last solve confirms those frames too
            self.stack.process(fix.still_since, fix.t, fix.speed, locate)
        return self.stack.result(locate(exposed), exposed, self.camera.exposure_us, self.camera.gain)

    def _details(self, profile, exposed: float, detection, preview) -> dict:
        target, pointing = self.ctx.target_state, self.ctx.telescope_state.pointing
        has_target = target.has_target()
        position = pointing.at(exposed)
        offset = guidance.predicted_offset(self.ctx, exposed)
        solved = self.ctx.solver_state.last_solved
        return {
            "time": datetime.datetime.fromtimestamp(exposed).astimezone().isoformat(timespec="milliseconds"),
            "exposure_us": float(self.camera.exposure_us),
            "gain": float(self.camera.gain),
            "profile": profile.name,
            "target": {"name": target.name or None, "kind": target.kind, "ra": float(target.ra),
                       "dec": float(target.dec)} if has_target else None,
            "pointing": None if position is None else {"ra": float(position[0]), "dec": float(position[1]),
                                                       "roll": float(pointing.fix.roll)},
            "pointing_age_s": round(guidance.solve_age(self.ctx, exposed), 2) if solved else None,
            "target_distance_deg": None if offset is None else round((offset[0] ** 2 + offset[1] ** 2) ** 0.5, 4),
            "object_detected": detection is not None,
            "calibrated": guidance.valid_calibration(self.ctx) is not None,
            "stacked_frames": preview.stacked or None,
            "stacked_exposure_us": preview.total_exposure_us if preview.stacked else None,
        }

    def _write(self, frame, target: Optional[str], when, details: dict, preview, manual: bool):
        """ On the save thread """
        try:
            stack = enlarge(preview.image) if manual and preview.stacked else None
            self.store.save(frame, target, when, details=details, stack=stack)
        except (IOError, OSError) as e:
            print(f"Imaging save failed: {e}")
            self.state.auto_enabled = False  # e.g. disk full: stop instead of spinning
            self.state.set_result("Save failed")
            return
        self.state.frames_saved += 1
        if manual:
            self.state.captured = preview
            self.state.set_result("Saved")

    # ---------- calibration ----------
    def _end_calibration(self, message: str):
        if self.run_calibration is not None:
            self.run_calibration = None
            self.state.set_message(message)
        self.state.calibrating = False

    def _calibrate(self, found, now: float):
        ctx, state = self.ctx, self.state
        try:
            if state.calibration_requested.is_set():
                state.calibration_requested.clear()
                check_start(ctx, found, guidance.solve_age(ctx, now) <= guidance.MAX_SOLVE_AGE_S)
                self.run_calibration, state.calibrating = CalibrationRun(now), True
                state.set_message("Calibrating: hold still")
            run = self.run_calibration
            if run is None or not run.add(found, now):
                return
            target = ctx.target_state
            old = state.calibration
            result = run.solve(ctx.telescope_state.pointing, (target.ra, target.dec), ctx.telescope_optics.focal_length,
                               self._mirrored(), finder_pixel(ctx.solver_state.target_pixel))
        except CalibrationError as e:
            self.run_calibration, state.calibrating = None, False
            state.set_message(str(e))
            return
        try:
            self._keep_calibration(result)
        except Exception as e:
            print(f"Calibration not saved: {e}")
            state.calibration = old
            self._end_calibration("Calibration could not be saved")
            return
        self._end_calibration("Calibrated")

    def _mirrored(self) -> bool:
        return self.settings.settings.imaging_guide.mirrored if self.settings is not None else False

    def _keep_calibration(self, c):
        self.state.calibration = c
        if self.settings is not None:
            self.settings.update({"imaging_guide": {
                "calibrated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "offset_x": c.offset_x,
                "offset_y": c.offset_y, "rotation": c.rotation, "finder_pixel": c.finder_pixel}})

    # ---------- main loop ----------
    def step(self) -> bool:
        """ One iteration. Returns True if a frame was captured (caller should not sleep). """
        connected = self._ensure_connected()
        state = self.state
        profile = self._follow_target()
        now = time.time()
        state.target_in_field = target_in_field(self.ctx, now, guidance.current_detection(self.ctx, now))

        manual = state.manual_requested.is_set()
        if manual:
            state.manual_requested.clear()
            if not connected:
                state.set_result("Failed")
                return False
        live = state.live_view
        if live and not self.was_live:
            state.live_since = now
        self.was_live = live
        if not live:
            self._reset_feedback()
            state.calibration_requested.clear()
            self._end_calibration("Calibration stopped")
        auto = state.auto_enabled and state.target_in_field and not manual
        if not connected or not (manual or auto or live):
            return False

        if not manual or live:
            self._apply_profile(profile)
        frame = self.camera.capture()
        if frame is None:
            self._set_disconnected()
            if manual or auto:
                state.set_result("Failed")
            return False
        exposed = time.time() - self.camera.exposure_us / 2e6
        found = self._look_at(frame, exposed, profile)
        if manual or auto:
            name = None if manual else self.ctx.target_state.name or "unnamed"
            self.saves.submit(frame, name, datetime.datetime.fromtimestamp(exposed),
                              self._details(profile, exposed, state.detection or found, state.preview),
                              state.preview, manual)
        if live:
            self._calibrate(found, exposed)
        if not manual:  # manual captures use the settings as they are
            self._configure(*self.exposure.next(profile, frame, found, self.camera.exposure_us, self.camera.gain,
                                                self.camera.limits, state.exposure_override, state.gain_override))
        return True

    def run(self):
        self.running = True
        self.saves.start()
        try:
            while self.running:
                try:
                    captured = self.step()
                except Exception as e:  # keep the thread alive across driver errors
                    print(f"Imaging error: {e}")
                    self._set_disconnected()
                    captured = False
                if not captured:
                    time.sleep(self.idle_sleep)
        finally:
            self.saves.finish()

    def stop(self):
        self.running = False
