
from pathlib import Path
import numpy as np
import cv2
from picamera2 import Picamera2
from controls.pid import PIDController
from aruco.detection import track_and_render_marker,detect_markers
from calibration.get_calibration_settings import get_camera_calibration
from gpiozero import AngularServo
# from gpiozero.pins.pigpio import PiGPIOFactory
from gpiozero import Device


# Device.pin_factory = PiGPIOFactory()

import time
# Initialize OpenCV window
cv2.startWindowThread()

# ARUCO Config
aruco_dict_type = cv2.aruco.DICT_6X6_250
aruco_dict = cv2.aruco.getPredefinedDictionary(aruco_dict_type)
parameters = cv2.aruco.DetectorParameters()

# Camera Config and Start
picam2 = Picamera2()
picam2.configure(picam2.create_preview_configuration(main={"format": 'XRGB8888', "size": (1280, 720)}))
picam2.start()

## Calibration Settings (run from inside src folder)
calibration_path = Path("./calibration/imx500_1280x720")
mpath = calibration_path/"cameraMatrix.pkl"
dpath = calibration_path/"dist.pkl"
camera_matrix, distoration_coeff = get_camera_calibration(mpath, dpath)

# Define the PID Controller
pan_controller = PIDController(Kp=1, Ki=0.0, Kd=1)
tilt_controller = PIDController(Kp=1, Ki=0, Kd=2)

# Servo angle limits
PAN_MIN = -90
PAN_MAX = 90
TILT_MIN = -90
TILT_MAX = 90

SHOW_FEED = False
# Add other servo config
pan_servo = AngularServo(17, min_angle=PAN_MIN, max_angle=PAN_MAX)
tilt_servo = AngularServo(18, min_angle=TILT_MIN, max_angle=TILT_MAX)

try:
    start_time = time.time()
    # Data columns: Time, Pan_Error (deg), Pan_Angle, Tilt_Error (deg), Tilt_Angle
    data_array = np.empty((0, 5))
    
    current_pan = pan_servo.angle
    current_tilt = tilt_servo.angle
    while True:
        # Capture frame-by-frame
        
        elapsed_time = time.time() - start_time
        im = picam2.capture_array()
        markers = detect_markers(im, aruco_dict, parameters)
            
        if markers:
            for m in markers:
                T = track_and_render_marker(
                                im,
                                m[0],
                                m[1],
                                camera_matrix,
                                distoration_coeff,
                            )
                R = T[:-1, -1]
                x, y, z = R
                
                # Calculate error
                pan_error_rad = np.arctan2(x, z)
                pan_error_deg = np.degrees(pan_error_rad)
                
                tilt_error_rad = np.arctan2(y, z)
                tilt_error_deg = np.degrees(tilt_error_rad)
                
                pan_correction = pan_controller.compute(
                                pan_error_deg, elapsed_time
                            )
                tilt_correction = tilt_controller.compute(
                    tilt_error_deg, elapsed_time
                )
                
                new_pan = current_pan - pan_correction
                new_tilt = current_tilt - tilt_correction
                
                current_pan = np.clip(new_pan, PAN_MIN, PAN_MAX)
                current_tilt = np.clip(new_tilt, TILT_MIN, TILT_MAX)
                
                # Update the servoes
                pan_servo.angle = current_pan
                tilt_servo.angle = current_tilt
                
                data_entry = np.array(
                                [
                                    [
                                        elapsed_time,
                                        np.abs(pan_error_deg),
                                        new_pan,
                                        np.abs(tilt_error_deg),
                                        new_tilt,
                                    ]
                                ]
                            )
                data_array = np.vstack((data_array, data_entry))
                

        # Display the resulting frame
        if SHOW_FEED:
            cv2.imshow("Camera", im)
    
        # Break the loop if 'q' is pressed
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
except Exception as e:
    cv2.destroyAllWindows()
    raise ValueError(f"Failed {e}")
finally:
    print("Got array",data_array)
    np.savetxt("./data.txt",data_array)

    