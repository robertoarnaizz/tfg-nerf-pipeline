import argparse
import os
import sys
import subprocess
from fabric import Connection
from termcolor import colored
import config
import json
import random
from pathlib import Path
from datetime import datetime
import shutil
import time

def check_remote_space(c):
    """Verifica y muestra el espacio disponible en la Jetson."""
    print(colored("🔍 Verificando espacio en disco remoto...", "cyan"))
    try:
        # Verificamos espacio en la partición donde está el home
        result = c.run("df -h /home/robot", hide=True)
        print(colored(result.stdout.strip(), "white"))
        
        # Opcional: Parsear para advertencia si queda poco espacio
        lines = result.stdout.strip().split("\n")
        if len(lines) >= 2:
            try:
                parts = lines[1].split()
                avail = parts[3] # 5.5G
                
                if 'M' in avail:
                    print(colored(f"⚠️  ADVERTENCIA: Queda muy poco espacio libre ({avail}).", "yellow", attrs=["bold"]))
                elif 'G' in avail:
                    gb = float(avail.replace('G', ''))
                    if gb < 5.0:
                        print(colored(f"⚠️  ADVERTENCIA: Queda poco espacio libre ({avail}). Considera usar --clean-all", "yellow", attrs=["bold"]))
            except:
                pass
    except Exception as e:
        print(colored(f"⚠️ No se pudo verificar el espacio en disco: {e}", "yellow"))

def clean_remote_all(c):
    """Borra TODOS los datos en data/ y processed/ remotos."""
    print(colored(f"☢️  EJECUTANDO LIMPIEZA TOTAL (--clean-all)", "red", attrs=["bold", "blink"]))
    print(colored(f"   Borrando TODO en {config.REMOTE_RAW_DATA_DIR} y {config.REMOTE_PROCESSED_DIR}...", "red"))
    
    try:
        result = c.run(f"rm -rf {config.REMOTE_RAW_DATA_DIR} {config.REMOTE_PROCESSED_DIR}", warn=True)
        if result.failed:
            raise Exception("Permission denied or other error")
    except Exception:
        print(colored("⚠️  Borrado normal falló. Intentando borrar usando Docker (root)...", "yellow"))
        try:
            docker_cmd = f"jetson-containers run -v {config.REMOTE_ROOT_DIR}:{config.REMOTE_ROOT_DIR} $(autotag nerfstudio) rm -rf {config.REMOTE_RAW_DATA_DIR} {config.REMOTE_PROCESSED_DIR}"
            c.run(docker_cmd)
        except Exception as e:
            print(colored(f"❌ Falló el borrado con Docker: {e}", "red"))
            sys.exit(1)

    c.run(f"mkdir -p {config.REMOTE_RAW_DATA_DIR}")
    c.run(f"mkdir -p {config.REMOTE_PROCESSED_DIR}")
    
    print(colored("✅ Limpieza total completada. Espacio liberado.", "green"))

def main():
    parser = argparse.ArgumentParser(description="Pipeline de procesado y entrenamiento NeRF")
    parser.add_argument("--input", required=True, help="Nombre de la carpeta del experimento (ej: botella_test)")
    parser.add_argument("--name", help="Nombre de salida opcional")
    parser.add_argument("--train-split", type=float, default=0.9, help="Porcentaje de train (0.0-1.0)")
    parser.add_argument("--val-split", type=float, default=0.0, help="Porcentaje de val (0.0-1.0)")
    parser.add_argument("--test-split", type=float, default=0.1, help="Porcentaje de test (0.0-1.0)")
    parser.add_argument("--camera-type", default="perspective", 
                        choices=["perspective", "fisheye", "equirectangular", "pinhole", "simple_pinhole"],
                        help="Tipo de cámara para COLMAP (default: perspective)")
    parser.add_argument("--matching-method", default="vocab_tree", 
                        choices=["exhaustive", "sequential", "vocab_tree"],
                        help="Método de matching para COLMAP (default: vocab_tree)")
    parser.add_argument("--clean-all", action="store_true", 
                        help="Borra TODO el contenido de data/ y processed/ en la Jetson antes de empezar (¡CUIDADO!)")
    parser.add_argument("--num-frames", type=int, default=None,
                        help="(Solo vídeo) Número de frames a extraer del vídeo para COLMAP. "
                             "Por defecto usa el valor de nerfstudio (~300). "
                             "Aumentar (ej: 600) puede mejorar la reconstrucción.")
    args = parser.parse_args()

    # Validar splits
    total_split = args.train_split + args.val_split + args.test_split
    if abs(total_split - 1.0) > 1e-5:
        print(colored(f"❌ Error: Los porcentajes de split deben sumar 1.0 (Suman: {total_split})", "red"))
        sys.exit(1)

    experiment_name = args.input
    
    # =========================================================================
    # 1. AUTO-DETECCIÓN Y BÚSQUEDA DE ARCHIVOS
    # =========================================================================
    print(colored(f"🔍 Buscando experimento '{experiment_name}'...", "cyan"))

    video_dir = os.path.join(config.LOCAL_RAW_DATA_ROOT, "video", experiment_name)
    images_dir = os.path.join(config.LOCAL_RAW_DATA_ROOT, "images", experiment_name)

    mode = None
    video_filename = None
    local_source_path = None
    num_input_images = 0 # Variable para guardar el conteo

    # Paso A: Buscar en VIDEO
    if os.path.isdir(video_dir):
        mode = "VIDEO"
        local_source_path = video_dir
        # Buscar archivo de video
        video_extensions = (".mp4", ".mov", ".avi", ".MKV", ".mkv")
        found_videos = [f for f in os.listdir(video_dir) if f.lower().endswith(video_extensions)]
        
        if not found_videos:
            print(colored(f"❌ Error: Carpeta de video encontrada en '{video_dir}' pero no contiene archivos de video.", "red"))
            sys.exit(1)
        
        video_filename = found_videos[0] # Tomamos el primero
        print(colored(f"✅ MODO VIDEO DETECTADO: {video_filename}", "green"))
        num_input_images = 1 # Es un video

    # Paso B: Buscar en IMAGENES (si no es video)
    elif os.path.isdir(images_dir):
        mode = "IMAGES"
        local_source_path = images_dir
        
        # --- CONTAR IMÁGENES ---
        image_extensions = (".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif")
        num_input_images = len([f for f in os.listdir(images_dir) if f.lower().endswith(image_extensions)])
        
        print(colored(f"✅ MODO IMÁGENES DETECTADO", "green"))
        print(colored(f"📸 Imágenes originales encontradas: {num_input_images}", "cyan"))

    # Paso C: Error
    else:
        print(colored(f"❌ Error: No se encontró la carpeta '{experiment_name}' en video/ ni en images/.", "red"))
        sys.exit(1)

    # =========================================================================
    # 2. CONEXIÓN Y LIMPIEZA REMOTA
    # =========================================================================
    print(colored("🔌 Conectando a la Jetson...", "cyan"))
    key_path = os.path.expanduser(config.JETSON_KEY_PATH)
    connect_kwargs = {"key_filename": key_path}
    
    try:
        c = Connection(
            host=config.JETSON_HOST,
            user=config.JETSON_USER,
            connect_kwargs=connect_kwargs
        )
        c.run("echo 'Connection successful'", hide=True)
    except Exception as e:
        print(colored(f"❌ Error de conexión SSH: {e}", "red"))
        sys.exit(1)

    # Rutas remotas
    remote_exp_raw_dir = os.path.join(config.REMOTE_RAW_DATA_DIR, experiment_name)
    remote_exp_processed_dir = os.path.join(config.REMOTE_PROCESSED_DIR, experiment_name)

    # Verificar espacio antes de limpiar/subir
    check_remote_space(c)

    if args.clean_all:
        clean_remote_all(c)
    else:
        # Limpieza estándar (solo el experimento actual)
        print(colored(f"🧹 Limpiando directorio remoto del experimento: {experiment_name}", "yellow"))
        c.run(f"rm -rf {remote_exp_raw_dir} {remote_exp_processed_dir}")
        # Aseguramos que existan los padres
        c.run(f"mkdir -p {config.REMOTE_RAW_DATA_DIR}")
        c.run(f"mkdir -p {config.REMOTE_PROCESSED_DIR}")

    # =========================================================================
    # 3. UPLOAD (Subida de datos)
    # =========================================================================
    print(colored(f"🚀 Subiendo datos a la Jetson ({mode})...", "cyan"))
    
    # Usamos scp -r para subir la carpeta entera
    scp_cmd = [
        "scp", "-r", "-i", key_path,
        local_source_path,
        f"{config.JETSON_USER}@{config.JETSON_HOST}:{config.REMOTE_RAW_DATA_DIR}"
    ]
    
    ret = subprocess.run(scp_cmd)
    if ret.returncode != 0:
        print(colored("❌ Error en la subida de archivos (scp).", "red"))
        sys.exit(1)
    
    print(colored("✅ Subida completada.", "green"))

    # =========================================================================
    # 4. PROCESADO REMOTO (Docker)
    # =========================================================================
    print(colored("⚙️  Iniciando procesado remoto en Jetson...", "cyan"))

    container_cmd_prefix = f"jetson-containers run -v {config.REMOTE_ROOT_DIR}:{config.REMOTE_ROOT_DIR} $(autotag nerfstudio)"
    
    if mode == "VIDEO":
        data_path = os.path.join(remote_exp_raw_dir, video_filename)
        ns_cmd = (f"ns-process-data video --data {data_path}"
                  f" --output-dir {remote_exp_processed_dir}"
                  f" --camera-type {args.camera_type}"
                  f" --matching-method {args.matching_method}")
        if args.num_frames is not None:
            ns_cmd += f" --num-frames-target {args.num_frames}"
    else: # IMAGENES
        data_path = remote_exp_raw_dir
        ns_cmd = f"ns-process-data images --data {data_path} --output-dir {remote_exp_processed_dir} --camera-type {args.camera_type} --matching-method {args.matching_method}"

    chown_cmd = f"chown -R $(id -u):$(id -g) {remote_exp_processed_dir}"
    full_remote_cmd = f'{container_cmd_prefix} bash -c "{ns_cmd} && {chown_cmd}"'
    
    print(colored(f"Ejecutando: {full_remote_cmd}", "yellow"))
    print(colored("⏳ Cronómetro iniciado...", "magenta"))
    
    # --- CRONÓMETRO ---
    start_time = time.time()
    
    try:
        c.run(full_remote_cmd, pty=True)
    except Exception as e:
        print(colored(f"❌ Error durante el procesado remoto: {e}", "red"))
        sys.exit(1)

    end_time = time.time()
    jetson_duration = end_time - start_time
    print(colored("✅ Procesado remoto finalizado.", "green"))
    print(colored(f"⏱️  Tiempo de ejecución en Jetson: {jetson_duration:.2f} segundos ({int(jetson_duration//60)}m {int(jetson_duration%60)}s)", "magenta"))

    # =========================================================================
    # 5. DOWNLOAD (Descarga de resultados)
    # =========================================================================
    print(colored("⬇️  Descargando datos procesados...", "cyan"))
    
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    temp_download_dir = os.path.join(config.LOCAL_PROCESSED_ROOT, f"temp_{timestamp}")
    os.makedirs(temp_download_dir, exist_ok=True)
    final_versioned_dir = os.path.join(config.LOCAL_PROCESSED_ROOT, experiment_name, timestamp)
    
    scp_down_cmd = [
        "scp", "-r", "-i", key_path,
        f"{config.JETSON_USER}@{config.JETSON_HOST}:{remote_exp_processed_dir}",
        temp_download_dir
    ]
    
    ret = subprocess.run(scp_down_cmd)
    if ret.returncode != 0:
        print(colored("❌ Error en la descarga de archivos (scp).", "red"))
        sys.exit(1)

    downloaded_exp_path = os.path.join(temp_download_dir, experiment_name)
    
    if not os.path.exists(downloaded_exp_path):
        print(colored(f"❌ Error: No se encontró la carpeta del experimento descargada en {downloaded_exp_path}", "red"))
        sys.exit(1)

    try:
        os.makedirs(os.path.dirname(final_versioned_dir), exist_ok=True)
        shutil.move(downloaded_exp_path, final_versioned_dir)
        print(colored(f"✅ Datos movidos a: {final_versioned_dir}", "green"))
    except Exception as e:
        print(colored(f"❌ Error moviendo archivos a ubicación final: {e}", "red"))
        sys.exit(1)
    finally:
        if os.path.exists(temp_download_dir):
            shutil.rmtree(temp_download_dir)

    local_processed_exp_dir = final_versioned_dir
    print(colored(f"✅ Datos descargados y versionados en: {local_processed_exp_dir}", "green"))

    # =========================================================================
    # 5.1 VERIFICACIÓN DE TRANSFORMS.JSON
    # =========================================================================
    transforms_path = os.path.join(local_processed_exp_dir, "transforms.json")
    if not os.path.exists(transforms_path):
        print(colored(f"❌ Error Crítico: No se encontró '{transforms_path}'.", "red"))
        print(colored("   Esto indica que el procesado remoto (COLMAP) falló y no generó la reconstrucción.", "red"))
        sys.exit(1)
    
    print(colored(f"✅ Archivo transforms.json verificado.", "green"))

    # --- GUARDAR ESTADÍSTICAS (STATS.JSON) ---
    stats_data = {
        "num_input_images": num_input_images,
        "jetson_time_seconds": jetson_duration,
        "jetson_time_formatted": f"{int(jetson_duration // 60)}m {int(jetson_duration % 60)}s",
        "timestamp": timestamp,
        "experiment_name": experiment_name
    }
    stats_path = os.path.join(local_processed_exp_dir, "stats.json")
    
    try:
        with open(stats_path, "w") as f:
            json.dump(stats_data, f, indent=4)
        print(colored(f"📝 Estadísticas guardadas en: {stats_path}", "blue"))
    except Exception as e:
        print(colored(f"⚠️ No se pudo guardar stats.json: {e}", "yellow"))

    # =========================================================================
    # 5.2 CREACIÓN DE SPLITS (Train/Val/Test)
    # =========================================================================
    create_train_val_test_split(transforms_path, args.train_split, args.val_split, args.test_split)

    # =========================================================================
    # 6. TRAIN (Entrenamiento Local)
    # =========================================================================
    print(colored("🧠 Iniciando entrenamiento local (ns-train nerfacto)...", "cyan"))
    
    python_bin_dir = os.path.dirname(config.LOCAL_PYTHON_PATH)
    ns_train_path = os.path.join(python_bin_dir, "ns-train")
    
    if os.path.exists(ns_train_path):
        executable = ns_train_path
    else:
        executable = "ns-train"

    train_cmd = [
        executable, "nerfacto",
        "--data", local_processed_exp_dir
    ]
    
    final_exp_name = args.name if args.name else experiment_name
    train_cmd.extend(["--experiment-name", final_exp_name])

    print(colored(f"Ejecutando: {' '.join(train_cmd)}", "yellow"))
    
    try:
        subprocess.run(train_cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(colored(f"❌ Error en el entrenamiento local: {e}", "red"))
        sys.exit(1)
    except FileNotFoundError:
        print(colored("❌ Error: No se encontró el comando 'ns-train'. Asegúrate de estar en el entorno conda correcto.", "red"))
        sys.exit(1)

    print(colored("✅ Pipeline finalizado con éxito.", "green"))

def create_train_val_test_split(transforms_path, train_ratio, val_ratio, test_ratio):
    """
    Lee transforms.json y divide los frames en train/val/test explícitamente.
    """
    print(colored(f"✂️  Generando splits: Train={train_ratio:.2f}, Val={val_ratio:.2f}, Test={test_ratio:.2f}", "cyan"))
    
    try:
        with open(transforms_path, "r") as f:
            data = json.load(f)
        
        frames = data.get("frames", [])
        if not frames:
            print(colored("⚠️  Advertencia: No se encontraron frames en transforms.json", "yellow"))
            return

        all_filenames = [f["file_path"] for f in frames]
        random.shuffle(all_filenames)
        
        total_frames = len(all_filenames)
        n_train = int(total_frames * train_ratio)
        n_val = int(total_frames * val_ratio)
        n_test = total_frames - n_train - n_val
        
        train_filenames = all_filenames[:n_train]
        val_filenames = all_filenames[n_train:n_train+n_val]
        test_filenames = all_filenames[n_train+n_val:]
        
        data["train_filenames"] = train_filenames
        data["val_filenames"] = val_filenames
        data["test_filenames"] = test_filenames
        
        print(colored(f"   Frames totales: {total_frames}", "cyan"))
        print(colored(f"   Train: {len(train_filenames)} | Val: {len(val_filenames)} | Test: {len(test_filenames)}", "cyan"))
        
        with open(transforms_path, "w") as f:
            json.dump(data, f, indent=4)
            
        print(colored("✅ transforms.json actualizado con splits.", "green"))
        
    except Exception as e:
        print(colored(f"❌ Error al generar splits: {e}", "red"))
        sys.exit(1)

if __name__ == "__main__":
    main()