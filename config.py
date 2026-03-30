import os

# =======================================================
# 1. CONFIGURACIÓN REMOTA (NVIDIA JETSON AGX ORIN 64Gb)
# =======================================================

JETSON_HOST = "192.168.1.XXX" 
JETSON_USER = "robot"  # Usuario en la Jetson
JETSON_KEY_PATH = "~/.ssh/id_rsa" 

# Rutas en la Jetson (Donde se procesarán los datos)
REMOTE_ROOT_DIR = "/home/robot/tfg_nerf"
REMOTE_RAW_DATA_DIR = os.path.join(REMOTE_ROOT_DIR, "data")
REMOTE_PROCESSED_DIR = os.path.join(REMOTE_ROOT_DIR, "processed")

# =======================================================
# 2. CONFIGURACIÓN LOCAL (WSL2) 
# =======================================================
# Ruta del intérprete de Python local
LOCAL_PYTHON_PATH = "/home/bluexi/miniconda3/envs/nerfstudio/bin/python"

# Ruta local donde se guardan los videos/datasets
LOCAL_DATA_DIR = "/home/bluexi/tfg_nerf"
LOCAL_RAW_DATA_ROOT = os.path.join(LOCAL_DATA_DIR, "data")
LOCAL_PROCESSED_ROOT = os.path.join(LOCAL_DATA_DIR, "processed")