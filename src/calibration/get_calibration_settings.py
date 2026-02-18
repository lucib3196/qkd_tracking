import pickle
from pathlib import Path

def get_camera_calibration(matrix_path: str|Path, camera_dist_path: str|Path):
    mpath = Path(matrix_path).resolve()
    dpath = Path(camera_dist_path).resolve()
    
    if not mpath.exists():
        raise ValueError(f"Failed to load calibration Matrix path {mpath} could not be resolved")
    if not dpath.exists():
        raise ValueError(f"Failed to load calibration Camera dist path {dpath} could not be resolved")

    with open(mpath, "rb") as file:
        camera_matrix = pickle.load(file)

    with open(dpath, "rb") as file:
        distortion_coeff = pickle.load(file)

    return camera_matrix, distortion_coeff


