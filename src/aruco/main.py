
from pathlib import Path

import cv2
from picamera2 import Picamera2

from aruco.detection import track_and_render_marker,detect_markers
from calibration.get_calibration_settings import get_camera_calibration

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

while True:
    # Capture frame-by-frame
    im = picam2.capture_array()
    markers = detect_markers(im, aruco_dict, parameters)
    if markers:
        for m in markers:
            track_and_render_marker(
                        im,
                        m[0],
                        m[1],
                        camera_matrix,
                        distoration_coeff,
                    )
            

    # Display the resulting frame
    cv2.imshow("Camera", im)
   
    # Break the loop if 'q' is pressed
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Release the camera and close windows
cv2.destroyAllWindows()