from pathlib import Path
import time
import numpy as np
import cv2

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from picamera2 import Picamera2
from gpiozero import AngularServo

from controls.pid import PIDController
from aruco.detection import track_and_render_marker, detect_markers
from calibration.get_calibration_settings import get_camera_calibration


app = FastAPI()

# =========================
# ARUCO CONFIG
# =========================
aruco_dict_type = cv2.aruco.DICT_6X6_250
aruco_dict = cv2.aruco.getPredefinedDictionary(aruco_dict_type)
parameters = cv2.aruco.DetectorParameters()

# =========================
# CAMERA SETUP
# =========================
picam2 = Picamera2()
picam2.configure(
    picam2.create_preview_configuration(
        main={"format": "XRGB8888", "size": (1280, 720)}
    )
)
picam2.start()

# =========================
# CALIBRATION
# =========================
calibration_path = Path("./calibration/imx500_1280x720")
mpath = calibration_path / "cameraMatrix.pkl"
dpath = calibration_path / "dist.pkl"
camera_matrix, dist_coeff = get_camera_calibration(mpath, dpath)

# =========================
# PID CONTROLLERS
# =========================
pan_controller = PIDController(Kp=1, Ki=0.0, Kd=1)
tilt_controller = PIDController(Kp=1, Ki=0, Kd=2)

PAN_MIN = -90
PAN_MAX = 90
TILT_MIN = -90
TILT_MAX = 90

servo = AngularServo(17, min_angle=PAN_MIN, max_angle=PAN_MAX)

current_pan = 0
current_tilt = 0
start_time = time.time()


# =========================
# FRAME GENERATOR
# =========================
def generate_frames():
    global current_pan, current_tilt

    while True:
        elapsed_time = time.time() - start_time
        frame = picam2.capture_array()

        markers = detect_markers(frame, aruco_dict, parameters)

        if markers:
            for m in markers:
                T = track_and_render_marker(
                    frame,
                    m[0],
                    m[1],
                    camera_matrix,
                    dist_coeff,
                )

                R = T[:-1, -1]
                x, y, z = R

                pan_error = np.degrees(np.arctan2(x, z))
                tilt_error = np.degrees(np.arctan2(y, z))

                pan_correction = pan_controller.compute(pan_error, elapsed_time)
                tilt_correction = tilt_controller.compute(tilt_error, elapsed_time)

                current_pan = np.clip(current_pan - pan_correction, PAN_MIN, PAN_MAX)
                current_tilt = np.clip(current_tilt - tilt_correction, TILT_MIN, TILT_MAX)

                servo.angle = current_tilt

        # Convert to JPEG
        ret, buffer = cv2.imencode(".jpg", frame)
        if not ret:
            continue

        frame_bytes = buffer.tobytes()

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
        )


# =========================
# ROUTES
# =========================
@app.get("/video")
def video_feed():
    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
