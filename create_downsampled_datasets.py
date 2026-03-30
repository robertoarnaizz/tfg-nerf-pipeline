import os
import shutil
from pathlib import Path
from PIL import Image
from tqdm import tqdm

def create_datasets():
    # Configuracion
    input_dir = Path("data/images/poster_prueba")
    downscaled_dir = Path("data/images/poster_prueba_downscaled")
    subsampled_dir = Path("data/images/poster_prueba_subsampled")

    # Verificacion de directorio de entrada
    if not input_dir.exists():
        print(f"Error: Directorio de entrada {input_dir} no existe.")
        return

    # Creacion de directorios de salida
    if downscaled_dir.exists():
        shutil.rmtree(downscaled_dir)
    downscaled_dir.mkdir(parents=True, exist_ok=True)

    if subsampled_dir.exists():
        shutil.rmtree(subsampled_dir)
    subsampled_dir.mkdir(parents=True, exist_ok=True)

    # Obtencion de todos los archivos de imagen
    valid_extensions = {".png", ".jpg", ".jpeg"}
    images = sorted([f for f in input_dir.iterdir() if f.suffix.lower() in valid_extensions and f.is_file()])

    print(f"Encontrados {len(images)} imágenes en {input_dir}")

    # Creacion del dataset downscaleado (50% de resolucion)
    print("Creando dataset downscaleado (50% de resolucion)...")
    for img_path in tqdm(images, desc="Downscaling"):
        try:
            with Image.open(img_path) as img:
                # Calculo del nuevo tamaño
                new_size = (img.width // 2, img.height // 2)
                # Redimensionamiento
                resized_img = img.resize(new_size, Image.Resampling.LANCZOS)
                # Guardado
                output_path = downscaled_dir / img_path.name
                resized_img.save(output_path)
        except Exception as e:
            print(f"Error procesando {img_path.name}: {e}")

    # Creacion del dataset subsampleado (50% de cantidad)
    print("Creando dataset subsampleado (50% de cantidad)...")
    # Tomar cada segunda imagen: index 0, 2, 4...
    subsampled_images = images[::2]
    
    for img_path in tqdm(subsampled_images, desc="Subsampling"):
        try:
            output_path = subsampled_dir / img_path.name
            shutil.copy2(img_path, output_path)
        except Exception as e:
             print(f"Error copiando {img_path.name}: {e}")

    print("\nGeneracion de dataset completada!")
    print(f"Downscaleado: {len(list(downscaled_dir.iterdir()))} -> {downscaled_dir}")
    print(f"Subsampleado: {len(list(subsampled_dir.iterdir()))} -> {subsampled_dir}")

if __name__ == "__main__":
    create_datasets()
