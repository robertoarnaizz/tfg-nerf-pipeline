import os
import shutil
from pathlib import Path

def create_subset():
    source_dir = Path("data/images/apartment")
    target_dir = Path("data/images/apartment_c10")
    
    # Crea el directorio si no existe
    if not target_dir.exists():
        target_dir.mkdir(parents=True)
        print(f"Directorio creado: {target_dir}")
    else:
        print(f"El directorio ya existe: {target_dir}")

    # Busca y copia los archivos
    count = 0
    for file_path in source_dir.glob("10_*.jpg"):
        target_file = target_dir / file_path.name
        shutil.copy2(file_path, target_file)
        count += 1
        if count % 10 == 0:
            print(f"Se han copiado {count} archivos...", end="\r")

    print(f"\n✅ Se han copiado {count} archivos de la cámara 10 a {target_dir}")

if __name__ == "__main__":
    create_subset()
