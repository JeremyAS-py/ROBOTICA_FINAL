# 👁️ Módulo de Visión — Yaku

Pipeline de visión por computadora para detección y clasificación de madurez de arándanos en tiempo real.

## Descripción General

Este módulo implementa un pipeline de 3 etapas:

```
Cámara → YOLOv8 (detección) → Filtrado multi-etapa → MobileNetV2 (clasificación) → Resultado
```

### Categorías de Madurez

| Categoría | Descripción |
|-----------|-------------|
| 🟢 **Verde** | Fruto inmaduro, no apto para cosecha |
| 🟡 **Intermedio** | Fruto en proceso de maduración |
| 🔵 **Maduro** | Fruto listo para cosecha |

---

## Scripts

### 1. `train_yolo_detector.py` — Entrenamiento del Detector

Entrena un modelo YOLOv8 Nano para detectar arándanos en imágenes.

```bash
# Uso básico
python train_yolo_detector.py --data ./data/data.yaml

# Personalizado
python train_yolo_detector.py \
    --data ./data/data.yaml \
    --epochs 50 \
    --imgsz 512 \
    --batch 8 \
    --device 0
```

**Parámetros principales:**

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `--data` | `./data/data.yaml` | Ruta al archivo YAML del dataset |
| `--epochs` | `50` | Número de épocas |
| `--imgsz` | `512` | Tamaño de imagen |
| `--batch` | `8` | Tamaño de batch |
| `--device` | `0` | Dispositivo (0=GPU, cpu=CPU) |
| `--lr0` | `0.0025` | Learning rate inicial |
| `--patience` | `10` | Early stopping patience |

**Salida:** `runs/detect/train/weights/best.pt`

---

### 2. `train_mobilenet_classifier.py` — Entrenamiento del Clasificador

Entrena un MobileNetV2 con transfer learning para clasificar la madurez de arándanos.

```bash
# Uso básico
python train_mobilenet_classifier.py --train-dir ./data/train --valid-dir ./data/valid

# Personalizado
python train_mobilenet_classifier.py \
    --train-dir ./data/train \
    --valid-dir ./data/valid \
    --epochs 30 \
    --batch-size 16 \
    --lr 0.0005 \
    --output ../models/mobilenet_blueberry.pth
```

**Parámetros principales:**

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `--train-dir` | `./data/train` | Directorio de entrenamiento (ImageFolder) |
| `--valid-dir` | `./data/valid` | Directorio de validación |
| `--epochs` | `25` | Número de épocas |
| `--batch-size` | `32` | Tamaño de batch |
| `--lr` | `1e-4` | Learning rate |
| `--output` | `mobilenet_blueberry.pth` | Ruta de salida del modelo |

**Data Augmentation aplicado:**
- Rotación aleatoria (±30°)
- Random resized crop (75%-100%)
- Flip horizontal
- Color jitter (brillo, contraste, saturación ±30%)

**Salida:** Classification report + Confusion matrix + modelo `.pth`

---

### 3. `realtime_classifier.py` — Inferencia en Tiempo Real

Ejecuta el pipeline completo de detección y clasificación en una Raspberry Pi con cámara.

```bash
# Uso básico (ejecutar en Raspberry Pi)
python realtime_classifier.py

# Con rutas personalizadas
python realtime_classifier.py \
    --yolo-weights ../models/best.pt \
    --mobilenet-weights ../models/mobilenet_blueberry.pth

# Sin ventana de visualización (headless)
python realtime_classifier.py --no-display

# Sin ROI
python realtime_classifier.py --no-roi
```

**Parámetros principales:**

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `--yolo-weights` | `./best.pt` | Ruta a pesos YOLO |
| `--mobilenet-weights` | `./mobilenet_blueberry.pth` | Ruta a pesos MobileNet |
| `--conf` | `0.4` | Confianza mínima YOLO |
| `--img-size` | `320` | Tamaño de imagen YOLO |
| `--cam-width` | `640` | Ancho de cámara |
| `--cam-height` | `480` | Alto de cámara |
| `--no-display` | `False` | Desactivar visualización |
| `--no-roi` | `False` | Desactivar ROI |

---

## Pipeline de Filtrado

Cada detección de YOLO pasa por 6 etapas de filtrado antes de ser clasificada:

```
Detección YOLO
    ↓
[1] Confianza > 0.4
    ↓
[2] Centro dentro de ROI (180-460, 100-380)
    ↓
[3] Filtro geométrico: área 250-12000 px², ratio 0.6-1.4
    ↓
[4] Filtro de piel: fracción YCrCb < 50%
    ↓
[5] Heurísticas HSV: saturación > 25, valor 25-240
    ↓
[6] Clasificación MobileNet: probabilidad > 50%
    ↓
Resultado: Verde / Intermedio / Maduro
```

---

## Archivos de Modelo Requeridos

| Archivo | Descripción | Generado por |
|---------|-------------|--------------|
| `best.pt` | Pesos del detector YOLOv8 | `train_yolo_detector.py` |
| `mobilenet_blueberry.pth` | Pesos del clasificador MobileNetV2 | `train_mobilenet_classifier.py` |

> **Nota:** Los archivos de modelo (`.pt`, `.pth`) están excluidos del control de versiones por `.gitignore`. Deben generarse entrenando los modelos o descargarse por separado.

---

## Requisitos

- Python 3.8+
- PyTorch
- Ultralytics (YOLOv8)
- OpenCV
- Pillow
- scikit-learn (solo para entrenamiento)
- picamera2 (solo en Raspberry Pi)
