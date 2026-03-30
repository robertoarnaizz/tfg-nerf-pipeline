"""
Crea dos subsets de 'habitacion' a partir de los frames ya procesados por COLMAP,
sin necesidad de volver a lanzar la Jetson:

  - habitacion_downscaled : mismas imágenes, resolución reducida al 50%
  - habitacion_subsampled : 50% de las imágenes (una de cada dos), resolución original

Fuente: processed/habitacion/<TIMESTAMP>/images/
Destino: data/images/habitacion_downscaled/
         data/images/habitacion_subsampled/
"""

import shutil
from pathlib import Path
from datetime import datetime
from PIL import Image
from tqdm import tqdm

from get_metrics import parse_folder_datetime

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────

PROCESSED_BASE   = Path("processed/habitacion")
OUT_DOWNSCALED   = Path("data/images/habitacion_downscaled")
OUT_SUBSAMPLED   = Path("data/images/habitacion_subsampled")
VALID_EXTENSIONS = {".png", ".jpg", ".jpeg"}

# ─── BUSCAR EL RUN MÁS RECIENTE ───────────────────────────────────────────────

def find_best_images_dir(processed_base: Path) -> Path:
    """
    Devuelve la carpeta 'images/' del run más reciente de processed/habitacion.
    Usa el datetime del nombre de carpeta (igual que get_metrics).
    """
    subdirs = [d for d in processed_base.iterdir() if d.is_dir()]
    if not subdirs:
        raise FileNotFoundError(f"No se encontraron runs en {processed_base}")

    parseable = [(parse_folder_datetime(d.name), d) for d in subdirs
                 if parse_folder_datetime(d.name) is not None]

    if parseable:
        best_run = max(parseable, key=lambda x: x[0])[1]
    else:
        best_run = max(subdirs, key=lambda d: d.stat().st_mtime)

    images_dir = best_run / "images"
    if not images_dir.exists():
        raise FileNotFoundError(f"No se encontró la carpeta 'images' en {best_run}")

    return images_dir


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    # 1. Localizar frames fuente
    images_dir = find_best_images_dir(PROCESSED_BASE)
    images = sorted(
        [f for f in images_dir.iterdir()
         if f.suffix.lower() in VALID_EXTENSIONS and f.is_file()]
    )

    if not images:
        print(f"❌ No se encontraron imágenes en {images_dir}")
        return

    print(f"📂 Fuente    : {images_dir}")
    print(f"🖼️  Imágenes  : {len(images)} frames")

    # 2. Preparar directorios de salida
    for out_dir in (OUT_DOWNSCALED, OUT_SUBSAMPLED):
        if out_dir.exists():
            print(f"⚠️  Borrando directorio existente: {out_dir}")
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)

    # 3. Dataset DOWNSCALED — mismas imágenes, 50% de resolución
    print(f"\n🔽 Creando dataset downscaled (50% resolución) → {OUT_DOWNSCALED}")
    for img_path in tqdm(images, desc="Downscaling"):
        try:
            with Image.open(img_path) as img:
                new_size = (img.width // 2, img.height // 2)
                img.resize(new_size, Image.Resampling.LANCZOS).save(
                    OUT_DOWNSCALED / img_path.name
                )
        except Exception as e:
            print(f"  ⚠️  Error en {img_path.name}: {e}")

    # 4. Dataset SUBSAMPLED — 1 de cada 2 imágenes, resolución original
    print(f"\n✂️  Creando dataset subsampled (50% cantidad) → {OUT_SUBSAMPLED}")
    subsampled = images[::2]
    for img_path in tqdm(subsampled, desc="Subsampling"):
        try:
            shutil.copy2(img_path, OUT_SUBSAMPLED / img_path.name)
        except Exception as e:
            print(f"  ⚠️  Error en {img_path.name}: {e}")

    # 5. Resumen
    n_down = len(list(OUT_DOWNSCALED.iterdir()))
    n_sub  = len(list(OUT_SUBSAMPLED.iterdir()))
    print(f"\n✅ Completado:")
    print(f"   habitacion_downscaled : {n_down} imágenes (resolución 50%)")
    print(f"   habitacion_subsampled : {n_sub} imágenes (cantidad 50%)")
    print(f"\n💡 Ahora se puede lanzar el pipeline con:")
    print(f"   python pipeline.py --input habitacion_downscaled --name habitacion_downscaled")
    print(f"   python pipeline.py --input habitacion_subsampled --name habitacion_subsampled")


if __name__ == "__main__":
    main()
