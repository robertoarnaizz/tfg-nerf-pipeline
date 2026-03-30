import config
from fabric import Connection
import os

def main():
    key_path = os.path.expanduser(config.JETSON_KEY_PATH)
    connect_kwargs = {"key_filename": key_path}
    
    print(f"Connecting to {config.JETSON_HOST}...")
    c = Connection(
        host=config.JETSON_HOST,
        user=config.JETSON_USER,
        connect_kwargs=connect_kwargs
    )
    
    # Comando para ejecutar la ayuda en el contenedor
    # También prueba la ayuda del subcomando 'images', ya que eso es lo que usamos
    cmd = "jetson-containers run $(autotag nerfstudio) ns-process-data images --help"
    
    print(f"Running: {cmd}")
    try:
        # pty=True simula un terminal, lo que docker -it espera
        result = c.run(cmd, warn=True, pty=True) 
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
