import os
import sys
import argparse
import subprocess
import json
from pathlib import Path
from datetime import datetime

def get_experiment_run(experiment_name, specific_timestamp=None):
    """
    Encuentra el config.yml de la ejecución especificada o la más reciente.
    """
    base_path = Path("outputs") / experiment_name / "nerfacto"
    
    if not base_path.exists():
        print(f"❌ Error: No se encontró la carpeta del experimento en outputs: {base_path}")
        return None, None

    # Obtener subdirectorios (timestamps)
    subdirs = [d for d in base_path.iterdir() if d.is_dir()]
    
    if not subdirs:
        print(f"❌ Error: No se encontraron ejecuciones en {base_path}")
        return None, None

    # Si se pide un timestamp específico
    if specific_timestamp:
        target_run = base_path / specific_timestamp
        if target_run.exists():
            config_path = target_run / "config.yml"
            if config_path.exists():
                return config_path, target_run
            else:
                print(f"❌ Error: El run '{specific_timestamp}' existe pero no tiene config.yml")
                return None, None
        else:
            print(f"❌ Error: No se encontró el run con timestamp '{specific_timestamp}'")
            print(f"   Runs disponibles: {[d.name for d in subdirs]}")
            return None, None

    # Por defecto: el más reciente
    latest_run = max(subdirs, key=lambda d: d.stat().st_mtime)
    config_path = latest_run / "config.yml"

    if not config_path.exists():
        print(f"❌ Error: No se encontró config.yml en {latest_run}")
        return None, None

    return config_path, latest_run

def list_available_runs(experiment_name):
    """Muestra todas las ejecuciones disponibles para un experimento."""
    base_path = Path("outputs") / experiment_name / "nerfacto"
    if not base_path.exists():
        print(f"❌ No se encontró el experimento '{experiment_name}'")
        return

    subdirs = sorted([d for d in base_path.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime, reverse=True)
    
    print(f"\n📅 Ejecuciones disponibles para '{experiment_name}':")
    for i, d in enumerate(subdirs):
        status = " (VIDEO)" # TODO: Detectar si es video o imágenes si es posible
        print(f"   [{i}] {d.name}")
    print("\n💡 Usa --timestamp <nombre_carpeta> para seleccionar una específica.\n")

def run_evaluation(config_path, output_dir):
    """
    Ejecuta ns-eval usando la configuración proporcionada.
    """
    output_path = output_dir / "eval_metrics.json"
    
    print(f"🚀 Ejecutando evaluación para: {config_path}")
    print(f"📂 Guardando métricas en: {output_path}")

    # Buscar ns-eval relativo al intérprete de python actual
    python_dir = os.path.dirname(sys.executable)
    ns_eval_path = os.path.join(python_dir, "ns-eval")
    
    if os.path.exists(ns_eval_path):
        executable = ns_eval_path
    else:
        executable = "ns-eval" # Fallback

    cmd = [
        executable,
        "--load-config", str(config_path),
        "--output-path", str(output_path)
    ]

    try:
        subprocess.run(cmd, check=True)
        return output_path
    except subprocess.CalledProcessError as e:
        print(f"❌ Error al ejecutar ns-eval: {e}")
        return None
    except FileNotFoundError:
        print(f"❌ Error: No se encontró el comando '{executable}'.")
        return None

def parse_folder_datetime(folder_name):
    """
    Intenta parsear el datetime codificado en el nombre de la carpeta.
    Soporta los dos formatos que genera el pipeline:
      - nerfacto : 2026-02-16_102638    (YYYY-MM-DD_HHMMSS)
      - processed: 2026-02-16_10-23-09  (YYYY-MM-DD_HH-MM-SS)
    Devuelve un datetime o None si no se puede parsear.
    """
    for fmt in ("%Y-%m-%d_%H%M%S", "%Y-%m-%d_%H-%M-%S"):
        try:
            return datetime.strptime(folder_name, fmt)
        except ValueError:
            continue
    return None


def calculate_registration_stats(experiment_name, run_dir=None):
    """
    Busca los datos procesados (stats.json y transforms.json) para calcular
    métricas de eficiencia y robustez.

    Estrategia de matching:
    - Parsea el datetime del NOMBRE de la carpeta.
    - Si se pasa run_dir, selecciona la carpeta processed/ cuyo datetime sea
      el más reciente que sea IGUAL O ANTERIOR al datetime del run.
    - Si no se puede parsear algún nombre, hace fallback a st_mtime.
    - Sin run_dir: usa la carpeta processed/ más reciente.
    """
    processed_base = Path("processed") / experiment_name

    if not processed_base.exists():
        return None

    subdirs = [d for d in processed_base.iterdir() if d.is_dir()]
    if not subdirs:
        return None

    target_data_dir = None

    if run_dir is not None:
        run_dt = parse_folder_datetime(run_dir.name)

        if run_dt is not None:
            # Candidatos: carpetas processed cuyo datetime (nombre) <= datetime del run
            candidates = []
            for d in subdirs:
                d_dt = parse_folder_datetime(d.name)
                if d_dt is not None and d_dt <= run_dt:
                    candidates.append((d_dt, d))

            if candidates:
                # El más reciente de los candidatos (más cercano en tiempo al run)
                target_data_dir = max(candidates, key=lambda x: x[0])[1]
            else:
                # Todos los processed son posteriores al run (caso raro).
                print(f"⚠️  Aviso: No se encontró carpeta processed/ anterior al run '{run_dir.name}'.")
                parseable = [(parse_folder_datetime(d.name), d) for d in subdirs if parse_folder_datetime(d.name)]
                if parseable:
                    target_data_dir = min(parseable, key=lambda x: x[0])[1]
                else:
                    target_data_dir = min(subdirs, key=lambda d: d.stat().st_mtime)
                print(f"   Usando la carpeta más antigua disponible: {target_data_dir.name}")
        else:
            # No se pudo parsear el nombre del run → fallback a mtime
            run_mtime = run_dir.stat().st_mtime
            candidates = [d for d in subdirs if d.stat().st_mtime <= run_mtime]
            target_data_dir = max(candidates, key=lambda d: d.stat().st_mtime) if candidates \
                else min(subdirs, key=lambda d: d.stat().st_mtime)
    else:
        # Sin run concreto: la carpeta processed más reciente por nombre
        parseable = [(parse_folder_datetime(d.name), d) for d in subdirs if parse_folder_datetime(d.name)]
        if parseable:
            target_data_dir = max(parseable, key=lambda x: x[0])[1]
        else:
            target_data_dir = max(subdirs, key=lambda d: d.stat().st_mtime)

    stats_path = target_data_dir / "stats.json"
    transforms_path = target_data_dir / "transforms.json"

    stats_info = {}

    if stats_path.exists():
        try:
            with open(stats_path, 'r') as f:
                stats_info = json.load(f)
        except Exception as e:
            print(f"⚠️ Aviso: No se pudo leer stats.json: {e}")

    registered_count = 0
    if transforms_path.exists():
        try:
            with open(transforms_path, 'r') as f:
                data = json.load(f)
                registered_count = len(data.get("frames", []))
        except Exception as e:
            print(f"⚠️ Aviso: No se pudo leer transforms.json: {e}")

    input_count = stats_info.get("num_input_images", 0)
    jetson_time = stats_info.get("jetson_time_formatted", "N/A")

    reg_percentage = (registered_count / input_count * 100) if input_count > 0 else 0

    return {
        "time": jetson_time,
        "input": input_count,
        "registered": registered_count,
        "percentage": reg_percentage,
        "source_dir": target_data_dir.name,
    }

def get_split_counts(run_dir, transforms_path):
    """
    Calcula cuántas imágenes se usaron en train, val y test replicando
    la lógica de Nerfstudio (NerfstudioDataParserConfig).

    Fuentes:
      - config.yml del run → eval_mode y train_split_fraction
      - transforms.json   → total de frames registrados
    """
    # --- Leer total de frames del transforms.json ---
    total = 0
    if transforms_path and transforms_path.exists():
        try:
            with open(transforms_path) as f:
                data = json.load(f)
            total = len(data.get("frames", []))
        except Exception:
            pass

    if total == 0:
        return None

    # --- Leer parámetros de split del config.yml ---
    config_file = run_dir / "config.yml"
    eval_mode = "fraction"          # por defecto nerfstudio
    train_fraction = 0.9            # por defecto nerfstudio

    if config_file.exists():
        try:
            with open(config_file) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("eval_mode:"):
                        eval_mode = line.split(":", 1)[1].strip()
                    elif line.startswith("train_split_fraction:"):
                        train_fraction = float(line.split(":", 1)[1].strip())
        except Exception:
            pass

    # --- Replicar lógica de NerfstudioDataParser ---
    # https://github.com/nerfstudio-project/nerfstudio/blob/main/nerfstudio/data/dataparsers/nerfstudio_dataparser.py
    if eval_mode == "fraction":
        num_train = round(total * train_fraction)
        num_eval  = total - num_train
        # val y test comparten el mismo split en modo fraction
        num_val  = num_eval
        num_test = num_eval
    elif eval_mode == "interval":
        # cada N imágenes una va a eval; N ≈ 1/(1-fraction)
        import math
        interval = max(1, math.round(1.0 / (1.0 - train_fraction)))
        num_eval  = total // interval
        num_train = total - num_eval
        num_val   = num_eval
        num_test  = num_eval
    else:
        # all-images mode u otros
        num_train = total
        num_val   = total
        num_test  = total

    return {
        "total":       total,
        "train":       num_train,
        "val":         num_val,
        "test":        num_test,
        "eval_mode":   eval_mode,
        "train_frac":  train_fraction,
    }


def display_metrics(metrics_path, experiment_name, sys_stats, split_counts=None):
    """
    Lee y muestra las métricas clave del JSON combinadas con las estadísticas del sistema.
    """
    if not metrics_path.exists():
        print(f"❌ Error: No se encontró el archivo de métricas: {metrics_path}")
        return

    # Leer métricas de calidad visual (Nerfstudio)
    with open(metrics_path, "r") as f:
        data = json.load(f)

    results = data.get("results", {})
    
    psnr = results.get("psnr", 0)
    ssim = results.get("ssim", 0)
    lpips = results.get("lpips", 0)

    print("\n" + "="*60)
    print(f"📊 INFORME FINAL DEL EXPERIMENTO: {experiment_name}")
    print("="*60)
    
    print(f"👀 CALIDAD VISUAL (NERFSTUDIO)")
    print(f"   🔹 PSNR  : {psnr:.2f} dB")
    print(f"   🔹 SSIM  : {ssim:.4f}")
    print(f"   🔹 LPIPS : {lpips:.4f}")
    print("-" * 60)
    
    if sys_stats:
        print(f"⚙️  EFICIENCIA Y ROBUSTEZ (JETSON COLMAP)")
        print(f"   📂 Datos origen              : {sys_stats['source_dir']}")
        print(f"   ⏱️  Tiempo Procesado (Jetson) : {sys_stats['time']}")
        print(f"   📸 Imágenes Entrada          : {sys_stats['input']}")
        print(f"   ✅ Imágenes Registradas      : {sys_stats['registered']}")
        print(f"   📉 Tasa de Éxito             : {sys_stats['percentage']:.2f}%")
        
        if sys_stats['percentage'] < 50:
            print(f"\n   ⚠️  ALERTA CRÍTICA: Tasa de registro baja (<50%).") 
            print(f"      Posibles causas: Falta de textura, poca iluminación o poco solape.")
        elif sys_stats['percentage'] < 90:
            print(f"\n   ⚠️  AVISO: Algunas imágenes se perdieron durante el proceso.")
    else:
        print("⚠️  No se encontraron datos de sistema (stats.json).")
        print("    Asegúrate de ejecutar el pipeline actualizado para generar estos datos.")

    if split_counts:
        print("-" * 60)
        print(f"📐 DISTRIBUCIÓN DEL DATASET (splits de entrenamiento)")
        print(f"   🔢 Total frames registrados : {split_counts['total']}")
        print(f"   🟢 Train                    : {split_counts['train']}")
        print(f"   🟡 Val  (= Test en ns)      : {split_counts['val']}")
        print(f"   🔵 Test                     : {split_counts['test']}")
        print(f"   ⚙️  Eval mode               : {split_counts['eval_mode']} ({split_counts['train_frac']*100:.0f}% / {(1-split_counts['train_frac'])*100:.0f}%)")

    print("="*60 + "\n")

def main():
    parser = argparse.ArgumentParser(description="Herramienta de análisis para experimentos de Nerfstudio.")
    parser.add_argument("--name", required=True, help="Nombre del experimento (ej: poster_prueba)")
    parser.add_argument("--list-runs", action="store_true", help="Listar todas las ejecuciones disponibles")
    parser.add_argument("--timestamp", help="Seleccionar una ejecución específica por su carpeta (timestamp)")
    
    args = parser.parse_args()

    if args.list_runs:
        list_available_runs(args.name)
        return

    config_path, run_dir = get_experiment_run(args.name, args.timestamp)
    
    if config_path:
        # Calcular estadísticas de sistema (Pipeline Híbrido)
        # Pasamos el nombre del directorio del run
        sys_stats = calculate_registration_stats(args.name, run_dir)

        # Ejecutar evaluación
        metrics_path = run_evaluation(config_path, run_dir)
        
        # Calcular distribución de splits
        processed_transforms = None
        if sys_stats:
            processed_dir = Path("processed") / args.name / sys_stats["source_dir"]
            processed_transforms = processed_dir / "transforms.json"
        split_counts = get_split_counts(run_dir, processed_transforms)

        # Mostrar informe completo
        if metrics_path:
            display_metrics(metrics_path, args.name, sys_stats, split_counts)

if __name__ == "__main__":
    main()