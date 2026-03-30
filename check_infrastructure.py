import sys
import os
from fabric import Connection
import config
from termcolor import colored

def main():
    # 1. Mostramos la ruta del intérprete de Python local
    print(f"Interprete de Python local: {sys.executable}")

    # 2. Conectamos a la Jetson
    print(f"Conectando a {config.JETSON_USER}@{config.JETSON_HOST}...")
    
    key_path = os.path.expanduser(config.JETSON_KEY_PATH)
    connect_kwargs = {"key_filename": key_path}
    
    try:
        c = Connection(
            host=config.JETSON_HOST,
            user=config.JETSON_USER,
            connect_kwargs=connect_kwargs
        )
        
        # Prueba de conexión
        c.run("echo 'Conexión exitosa'", hide=True)
        print("✅ SSH Connection established.")

        # 3. Aseguramos que los directorios remotos existen
        dirs_to_check = [config.REMOTE_RAW_DATA_DIR, config.REMOTE_PROCESSED_DIR]
        for remote_dir in dirs_to_check:
            print(f"Verificando directorio remoto: {remote_dir}")
            c.run(f"mkdir -p {remote_dir}")
        print("✅ Directories verified/created.")

        # 4. Verificamos jetson-containers / docker
        print("Verificando Docker status en Jetson...")
        # Usamos 'docker ps' como un simple check. 
        c.run("docker ps", hide=False)
        print("✅ Docker is operational.")

        print(colored('✅ SISTEMA LISTO PARA PROCESAR', 'green'))

    except Exception as e:
        print(colored(f"❌ Error durante la verificación de la infraestructura: {e}", 'red'))
        sys.exit(1)

if __name__ == "__main__":
    main()
