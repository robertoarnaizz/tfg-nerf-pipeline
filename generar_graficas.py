import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# 1. Configuración de estilo visual
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_context("paper", font_scale=1.2)

# 2. Cargar datos del CSV
print("📂 Leyendo resultados.csv...")
try:
    df = pd.read_csv('resultados/Resultados TFG.csv', sep=';', decimal=',') 
except FileNotFoundError:
    print("❌ Error: No se encuentra 'resultados.csv'.")
    exit()

# 3. Limpieza de Datos
# Reemplazar los 'NA' por nulos matemáticos
df.replace('NA', np.nan, inplace=True)

# Lista exacta de las columnas numéricas
cols_numericas = [
    'TIEMPO_MEDIO(S)', 'TIEMPO_DESV_TIP', 
    'PSNR_MEDIO', 'PSNR_DESV_TIP', 
    'SSIM_MEDIO', 'SSIM_DESV_TIP', 
    'LPIPS_MEDIO', 'LPIPS_DESV_TIP'
]

for col in cols_numericas:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')

# Filtrar los experimentos que SÍ terminaron (se ignoran los fallos SfM para estas gráficas)
df_validos = df.dropna(subset=['TIEMPO_MEDIO(S)']).copy()

# Rellenar con 0 las desviaciones típicas nulas
for col in ['TIEMPO_DESV_TIP', 'PSNR_DESV_TIP', 'SSIM_DESV_TIP', 'LPIPS_DESV_TIP']:
    df_validos[col] = df_validos[col].fillna(0)

print(f"✅ Procesando {len(df_validos)} experimentos válidos...")

# ================================================
# GRÁFICA 1: Tiempos de Procesado con Desviación
# ================================================
plt.figure(figsize=(12, 6))
ax = sns.barplot(data=df_validos, x='NOMBRE', y='TIEMPO_MEDIO(S)', color='#4C72B0', edgecolor='black', alpha=0.8)

# Añadir barras de error de tiempo
x_coords = [p.get_x() + 0.5 * p.get_width() for p in ax.patches]
y_coords = df_validos['TIEMPO_MEDIO(S)'].values
errores_tiempo = df_validos['TIEMPO_DESV_TIP'].values

ax.errorbar(x=x_coords, y=y_coords, yerr=errores_tiempo, fmt='none', c='black', capsize=5, elinewidth=1.5)

plt.xticks(rotation=45, ha='right')
plt.ylabel('Tiempo Medio de Procesado (segundos)')
plt.title('Coste Computacional por Experimento en Edge (Nvidia Jetson)')
plt.tight_layout()
plt.savefig('1_tiempos_con_error.png', dpi=300)

# ============================================================
# GRÁFICA 2: Frontera de Pareto (Tiempo vs PSNR con Error 2D)
# ============================================================
plt.figure(figsize=(11, 7))

# Colores para cada punto
colores = sns.color_palette("husl", len(df_validos))

# Errorbar en bucle para hacer la cruz 2D (Error en X y Error en Y)
for i in range(len(df_validos)):
    plt.errorbar(
        x=df_validos['TIEMPO_MEDIO(S)'].iloc[i], 
        y=df_validos['PSNR_MEDIO'].iloc[i],
        xerr=df_validos['TIEMPO_DESV_TIP'].iloc[i],
        yerr=df_validos['PSNR_DESV_TIP'].iloc[i],
        fmt='o', markersize=10, color=colores[i], 
        markeredgecolor='black', capsize=3, label=df_validos['NOMBRE'].iloc[i]
    )

plt.xscale('log')
plt.xlabel('Tiempo de Procesado (s) - Escala Logarítmica')
plt.ylabel('Calidad Geométrica (PSNR en dB)')
plt.title('Frontera de Eficiencia (Pareto): Calidad vs. Tiempo')

# Leyenda fuera del gráfico
plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=9)
plt.tight_layout()
plt.savefig('2_pareto_2D_error.png', dpi=300)

# ===================================================
# GRÁFICA 3: Calidad (PSNR y SSIM) con Desviaciones
# ===================================================
fig, ax1 = plt.subplots(figsize=(13, 6))

x = np.arange(len(df_validos['NOMBRE']))
width = 0.35

# Barras de PSNR
barras_psnr = ax1.bar(x - width/2, df_validos['PSNR_MEDIO'], width, label='PSNR (dB)', color='#4C72B0', edgecolor='black')
ax1.errorbar(x - width/2, df_validos['PSNR_MEDIO'], yerr=df_validos['PSNR_DESV_TIP'], fmt='none', c='black', capsize=4)
ax1.set_ylabel('PSNR (dB)', color='#4C72B0', fontweight='bold')
ax1.tick_params(axis='y', labelcolor='#4C72B0')

# Barras de SSIM en el eje secundario
ax2 = ax1.twinx()
barras_ssim = ax2.bar(x + width/2, df_validos['SSIM_MEDIO'], width, label='SSIM', color='#C44E52', edgecolor='black')
ax2.errorbar(x + width/2, df_validos['SSIM_MEDIO'], yerr=df_validos['SSIM_DESV_TIP'], fmt='none', c='black', capsize=4)
ax2.set_ylabel('SSIM', color='#C44E52', fontweight='bold')
ax2.tick_params(axis='y', labelcolor='#C44E52')

ax1.set_xticks(x)
ax1.set_xticklabels(df_validos['NOMBRE'], rotation=45, ha='right')
plt.title('Métricas de Calidad de Reconstrucción (con Desviación Típica)')

fig.tight_layout()
plt.savefig('3_metricas_completas.png', dpi=300)

print("🎉 ¡Gráficas generadas con éxito! Revisa la carpeta.")