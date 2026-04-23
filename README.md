# 🧠 TFG – Pipeline Híbrido para Reconstrucción 3D con NeRF

Este repositorio contiene el código auxiliar desarrollado como parte del **Trabajo de Fin de Grado (TFG)**. El proyecto implementa un pipeline de automatización para la reconstrucción de escenas 3D mediante **Neural Radiance Fields (NeRF)**, utilizando una arquitectura híbrida Edge-Local que combina una **NVIDIA Jetson AGX Orin 64 GB** (preprocesado remoto) y una **máquina local con GPU** bajo **WSL2** (entrenamiento).

---

## 📋 Índice

1. [Contexto y Motivación](#-contexto-y-motivación)
2. [Arquitectura del Sistema](#-arquitectura-del-sistema)
3. [Estructura del Repositorio](#-estructura-del-repositorio)
4. [Requisitos](#-requisitos)
5. [Configuración Inicial](#️-configuración-inicial)
6. [Scripts – Guía de Uso](#-scripts--guía-de-uso)
7. [Flujo Completo de Trabajo](#-flujo-completo-de-trabajo)
8. [Análisis de Resultados](#-análisis-de-resultados)

---

## 📥 Descarga de Datos

Los datos experimentales (vídeos originales, imágenes, datos procesados por COLMAP y modelos entrenados) **no se incluyen en este repositorio** debido a su tamaño (~50 GB).

### Estructura del Drive

```
tfg_nerf_datos/
│
├── 📁 data/
│   ├── video/                    # Vídeos originales de cada experimento
│   │   ├── botas/                  (.mp4, 20 MB)
│   │   ├── botas_dark/             (.mp4, 20 MB) — iluminación oscura
│   │   ├── botas_semidark/         (.mp4, 20 MB) — iluminación media
│   │   ├── habitacion/             (.mov, 218 MB)
│   │   ├── habitacion_low/         (.mov, 170 MB) — resolución reducida
│   │   ├── habitacion_05_60fps/    (.mov, 179 MB) — alta frecuencia
│   │   └── habitacion_lowlight/    (.mov, 308 MB) — poca luz
│   │
│   └── images/                   # Datasets en formato imagen (subsets)
│       ├── botas_downscaled/       — resolución al 50%
│       ├── botas_low/
│       ├── habitacion_1fps/        — subsampling temporal
│       ├── habitacion_2fps/
│       ├── habitacion_downscaled/
│       ├── habitacion_subsampled/
│       ├── poster_prueba/
│       ├── poster_prueba_downscaled/
│       └── poster_prueba_subsampled/
│
├── 📁 processed/                 # Salida de COLMAP (transforms.json + imágenes)
│   ├── botas/                    — una subcarpeta por ejecución (timestamp)
│   ├── botas_dark/
│   ├── botas_downscaled/
│   ├── botas_low/
│   ├── botas_semidark/
│   ├── habitacion/
│   ├── habitacion_05_60fps/
│   ├── habitacion_2fps/
│   ├── habitacion_downscaled/
│   ├── habitacion_low/
│   ├── habitacion_lowlight/
│   ├── habitacion_superrun/
│   ├── lego/
│   ├── poster_prueba/
│   ├── poster_prueba_downscaled/
│   └── poster_prueba_subsampled/
│
└── 📁 outputs/                   # Checkpoints y logs del entrenamiento NeRF
    ├── botas/nerfacto/
    ├── botas_dark/nerfacto/
    ├── habitacion/nerfacto/
    └── ... (un directorio por experimento)
```
---

## 🎯 Contexto y Motivación

Las técnicas NeRF requieren dos fases computacionalmente intensas pero de naturaleza diferente:

| Fase | Tipo de Carga | Hardware Óptimo |
|---|---|---|
| Preprocesado (COLMAP/SfM) | CPU-intensivo + I/O | Edge device (Jetson) |
| Entrenamiento NeRF | GPU-intensivo | PC con GPU dedicada |

Este proyecto diseña, implementa y evalúa un pipeline que distribuye ambas fases entre dispositivos especializados, midiendo el impacto de distintas condiciones de captura sobre la calidad de reconstrucción 3D (métricas PSNR, SSIM, LPIPS).

---

## 🏗️ Arquitectura del Sistema

```
┌─────────────────────────┐         SSH / SCP          ┌──────────────────────────────┐
│   Máquina Local (WSL2)  │ ◄────────────────────────► │  NVIDIA Jetson AGX Orin 64GB │
│                         │                            │                              │
│  - ns-train (nerfacto)  │                            │  - COLMAP (ns-process-data)  │
│  - Evaluación (ns-eval) │                            │  - Docker (jetson-containers)│
│  - Análisis y gráficas  │                            │  - SfM / Feature Matching    │
└─────────────────────────┘                            └──────────────────────────────┘
         ▲  Datos procesados (transforms.json)                   ▲  Video / Imágenes
         └────────────────────────── pipeline.py ────────────────┘
```

**Flujo del pipeline:**
1. **Upload** → Envío del vídeo/imágenes a la Jetson vía SCP
2. **Procesado remoto** → COLMAP + extracción de cámara en la Jetson (dentro de Docker)
3. **Download** → Descarga del `transforms.json` y datos procesados
4. **Train** → Entrenamiento NeRF local con `ns-train nerfacto`

---

## 📁 Estructura del Repositorio

```
tfg_nerf/
│
├── pipeline.py                     # ⭐ Script principal: pipeline E2E completo
├── get_metrics.py                  # 📊 Evaluación y reporte de métricas NeRF
├── check_infrastructure.py         # 🔧 Verificación de la infraestructura SSH/Docker
├── config.py                       # ⚙️  Configuración de rutas y credenciales
│
├── generar_graficas.py             # 📈 Generación de gráficas de resultados finales
├── create_downsampled_datasets.py  # 🖼️  Creación de subsets (downscaled/subsampled)
├── create_habitacion_subsets.py    # 🖼️  Creación de subsets del dataset 'habitacion'
├── create_subset.py                # 🖼️  Copia de imágenes filtradas por cámara
├── verify_remote_options.py        # 🔍 Verificación de opciones remotas
│
├── resultados/                     # 📂 Datos CSV con resultados experimentales
│   └── Resultados TFG.csv
│
├── Capturas de pantalla/           # 🖥️  Capturas de las reconstrucciones NeRF (usadas en la memoria del TFG)
│   ├── botas/
│   │   ├── Baseline/               — condiciones de captura estándar
│   │   ├── Downscaled/             — resolución reducida al 50%
│   │   ├── Subsampled/             — menor densidad de frames
│   │   └── Baja iluminacion/       — captura con poca luz
│   ├── habitacion/
│   │   ├── baseline/
│   │   ├── downscaled/
│   │   └── oversampled/            — mayor densidad de frames
│   └── poster/
│       ├── Baseline/
│       ├── Downscaled/
│       └── Subsampled/
│
├── 1_tiempos_con_error.png         # Gráfica: tiempos de procesado
├── 2_pareto_2D_error.png           # Gráfica: frontera de Pareto (calidad vs tiempo)
└── 3_metricas_completas.png        # Gráfica: métricas de calidad PSNR/SSIM
```

---

## 📦 Requisitos

### Máquina Local (WSL2)
- Python 3.10+
- [Nerfstudio](https://docs.nerf.studio/quickstart/installation.html) instalado en un entorno Conda

### Máquina Remota (NVIDIA Jetson AGX Orin)
- [`jetson-containers`](https://github.com/dusty-nv/jetson-containers) instalado y operativo
- Imagen Docker `nerfstudio` disponible (se gestiona automáticamente con `autotag`)
- Acceso SSH configurado mediante clave pública desde la máquina local

---

## ⚙️ Configuración Inicial

### 1. Editar `config.py`

Antes de ejecutar cualquier script, adapta el archivo `config.py` a tu entorno:

```python
# config.py

# --- Jetson (Remota) ---
JETSON_HOST      = "192.168.1.XXX"        # IP de la Jetson en la red local
JETSON_USER      = "robot"                 # Usuario SSH
JETSON_KEY_PATH  = "~/.ssh/id_rsa"         # Ruta a tu clave privada SSH

REMOTE_ROOT_DIR         = "/home/robot/tfg_nerf"
REMOTE_RAW_DATA_DIR     = "/home/robot/tfg_nerf/data"
REMOTE_PROCESSED_DIR    = "/home/robot/tfg_nerf/processed"

# --- Local (WSL2) ---
LOCAL_PYTHON_PATH       = "/home/TU_USUARIO/miniconda3/envs/nerfstudio/bin/python"
LOCAL_DATA_DIR          = "/home/TU_USUARIO/tfg_nerf"
LOCAL_RAW_DATA_ROOT     = "/home/TU_USUARIO/tfg_nerf/data"
LOCAL_PROCESSED_ROOT    = "/home/TU_USUARIO/tfg_nerf/processed"
```

### 2. Verificar la infraestructura

Comprueba que la conexión SSH y Docker funcionan correctamente:

```bash
python check_infrastructure.py
```

Si todo es correcto, verás: `✅ SISTEMA LISTO PARA PROCESAR`

---

## 📜 Scripts – Guía de Uso

### `pipeline.py` — Pipeline principal (End-to-End)

Ejecuta el ciclo completo: upload → procesado remoto → download → entrenamiento.

**Estructura de datos esperada:**
```
data/
├── video/<nombre_experimento>/<video>.mp4     ← Modo vídeo
└── images/<nombre_experimento>/<imagen>.jpg   ← Modo imágenes
```

**Uso básico:**
```bash
python pipeline.py --input <nombre_experimento>
```

**Opciones completas:**

| Argumento | Defecto | Descripción |
|---|---|---|
| `--input` | *(requerido)* | Nombre de la carpeta del experimento |
| `--name` | igual a `--input` | Nombre del experimento en `ns-train` |
| `--train-split` | `0.9` | Porcentaje de imágenes para entrenamiento |
| `--val-split` | `0.0` | Porcentaje para validación |
| `--test-split` | `0.1` | Porcentaje para test |
| `--camera-type` | `perspective` | Modelo de cámara para COLMAP |
| `--matching-method` | `vocab_tree` | Método de matching de COLMAP |
| `--num-frames` | *(automático)* | Nº de frames a extraer del vídeo |
| `--clean-all` | `False` | Borra **todos** los datos remotos antes de empezar |

**Ejemplos:**
```bash
# Experimento de vídeo con 600 frames y split 80/20
python pipeline.py --input cocina_test --num-frames 600 --train-split 0.8 --test-split 0.2

# Experimento con limpieza total del espacio remoto
python pipeline.py --input salon --clean-all

# Experimento de imágenes con matching exhaustivo
python pipeline.py --input poster_prueba --matching-method exhaustive
```

---

### `get_metrics.py` — Evaluación y métricas

Lanza `ns-eval` sobre un experimento entrenado y muestra un informe completo con métricas de calidad visual (PSNR, SSIM, LPIPS) y eficiencia del pipeline.

```bash
# Evaluar la ejecución más reciente de un experimento
python get_metrics.py --name <nombre_experimento>

# Listar todas las ejecuciones disponibles
python get_metrics.py --name <nombre_experimento> --list-runs

# Evaluar una ejecución específica
python get_metrics.py --name <nombre_experimento> --timestamp 2026-02-16_102638
```

**Ejemplo de salida:**
```
============================================================
📊 INFORME FINAL DEL EXPERIMENTO: botas_downscaled
============================================================
👀 CALIDAD VISUAL (NERFSTUDIO)
   🔹 PSNR  : 24.73 dB
   🔹 SSIM  : 0.7671
   🔹 LPIPS : 0.0777
------------------------------------------------------------
⚙️  EFICIENCIA Y ROBUSTEZ (JETSON COLMAP)
   📂 Datos origen              : 2026-02-26_09-46-06
   ⏱️  Tiempo Procesado (Jetson) : 11m 15s
   📸 Imágenes Entrada          : 317
   ✅ Imágenes Registradas      : 317
   📉 Tasa de Éxito             : 100.00%
------------------------------------------------------------
📐 DISTRIBUCIÓN DEL DATASET (splits de entrenamiento)
   🔢 Total frames registrados : 317
   🟢 Train                    : 285
   🟡 Val  (= Test en ns)      : 32
   🔵 Test                     : 32
   ⚙️  Eval mode               : fraction (90% / 10%)
============================================================
```

---

### `generar_graficas.py` — Gráficas de resultados

Genera tres gráficas de comparación entre experimentos a partir del CSV de resultados.
Requiere el archivo `resultados/Resultados TFG.csv` con los datos experimentales.

```bash
python generar_graficas.py
```

Genera:
- `1_tiempos_con_error.png` — Tiempos de procesado con desviación típica
- `2_pareto_2D_error.png` — Frontera de Pareto: calidad vs. tiempo
- `3_metricas_completas.png` — PSNR y SSIM comparados entre experimentos

---

### `create_downsampled_datasets.py` — Subsets de datos

Crea automáticamente dos variantes de un dataset de imágenes:
- **Downscaled**: mismas imágenes al 50% de resolución (reduce carga computacional)
- **Subsampled**: el 50% de las imágenes originales (menor densidad de capturas)

```bash
# Editar el script para apuntar al directorio de origen y ejecutar:
python create_downsampled_datasets.py
```

---

## 🔄 Flujo Completo de Trabajo

```mermaid
flowchart TD
    A[📂 Datos: vídeo o imágenes\nen data/video/ o data/images/] --> B

    B["🔧 Verificar infraestructura\npython check_infrastructure.py"] --> C

    C["🚀 Ejecutar pipeline\npython pipeline.py --input NOMBRE"] --> D

    D["☁️ Upload → Jetson\n(SCP)"] --> E
    E["⚙️ COLMAP en Jetson\n(Docker/ns-process-data)"] --> F
    F["⬇️ Download → Local\n(SCP + versionado)"] --> G
    G["🧠 Entrenamiento NeRF\n(ns-train nerfacto)"] --> H

    H["📊 Evaluar resultados\npython get_metrics.py --name NOMBRE"] --> I
    I["📈 Comparar experimentos\npython generar_graficas.py"]
```

---

## 📊 Análisis de Resultados

Los resultados experimentales del TFG se encuentran en `resultados/Resultados TFG.csv`. Las gráficas generadas por `generar_graficas.py` visualizan:

1. **Coste computacional** por experimento (tiempo en la Jetson)
2. **Frontera de Pareto** entre eficiencia y calidad (PSNR)
3. **Métricas de calidad** PSNR y SSIM comparadas entre condiciones de captura

Las métricas utilizadas para evaluar la calidad de reconstrucción son:

| Métrica | Interpretación | Mejor valor |
|---|---|---|
| **PSNR** (dB) | Relación señal-ruido pico | Mayor es mejor |
| **SSIM** | Similitud estructural (0–1) | Mayor es mejor |
| **LPIPS** | Similitud perceptual (red neuronal) | Menor es mejor |

---

## 📄 Licencia

Código desarrollado exclusivamente como material académico para el Trabajo de Fin de Grado. No se autoriza su uso comercial sin permiso explícito del autor.
