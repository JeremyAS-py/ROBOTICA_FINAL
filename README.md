<div align="center">

# Yaku 🫐

### Sistema Inteligente de Clasificación de Madurez de Arándanos con Riego Automatizado

*Visión artificial en tiempo real + control de riego inteligente sobre plataformas embebidas*

[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Arduino](https://img.shields.io/badge/Arduino-00979D?style=for-the-badge&logo=arduino&logoColor=white)](https://www.arduino.cc/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-00FFFF?style=for-the-badge&logo=yolo&logoColor=black)](https://docs.ultralytics.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![License: MIT](https://img.shields.io/badge/Licencia-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

---

## 📋 Descripción

**Yaku** es un sistema integral que combina visión artificial y control automatizado para la agricultura de precisión, enfocado en el cultivo de arándanos (*Vaccinium corymbosum*).

El sistema se compone de dos subsistemas principales:

1. **Subsistema de Visión** — Una Raspberry Pi equipada con cámara captura imágenes en tiempo real. Mediante un pipeline de dos etapas, primero se detectan los arándanos con **YOLOv8** y luego se clasifican según su nivel de madurez con **MobileNetV2** en tres categorías:
   - 🟢 **Verde** — Fruto inmaduro
   - 🟡 **Intermedio** — Fruto en proceso de maduración
   - 🔵 **Maduro** — Fruto listo para cosecha

2. **Subsistema de Riego** — Un microcontrolador Arduino lee sensores de humedad de suelo capacitivos y un sensor de luz TSL2561 para tomar decisiones de riego automático mediante lógica de histéresis, activando una bomba de agua a través de un módulo de relé.

---

## ✨ Características

| Característica | Descripción |
|---|---|
| 🔍 **Detección YOLO** | Localización robusta de arándanos en escenas complejas |
| 🧠 **Clasificación MobileNetV2** | Clasificación de madurez en tres niveles con alta precisión |
| 📸 **Inferencia en tiempo real** | Pipeline optimizado para Raspberry Pi con cámara |
| 🌱 **Riego automatizado** | Control inteligente basado en humedad de suelo y luminosidad |
| 📊 **Filtros geométricos y de color** | Preprocesamiento robusto con filtros de área, relación de aspecto y HSV |
| ⚙️ **Histéresis en control** | Evita activaciones/desactivaciones frecuentes de la bomba |
| 🧩 **Arquitectura modular** | Subsistemas independientes y desacoplados |

---

## 🏗️ Arquitectura del Sistema

```mermaid
graph LR
    subgraph "Subsistema de Visión — Raspberry Pi"
        A["📷 Picamera2"] --> B["YOLOv8<br/>Detección"]
        B --> C["Filtros<br/>Geométricos + Color"]
        C --> D["MobileNetV2<br/>Clasificación"]
        D --> E1["🟢 Verde"]
        D --> E2["🟡 Intermedio"]
        D --> E3["🔵 Maduro"]
    end

    subgraph "Subsistema de Riego — Arduino"
        F["🌡️ Sensor de<br/>Humedad de Suelo"] --> H["Arduino<br/>Uno/Nano"]
        G["💡 Sensor de Luz<br/>TSL2561"] --> H
        H --> I["Lógica de<br/>Histéresis"]
        I --> J["🔌 Módulo<br/>Relé"]
        J --> K["💧 Bomba<br/>de Agua"]
    end
```

> Para una descripción detallada de la arquitectura con diagramas de flujo, consulta [`docs/architecture.md`](docs/architecture.md).

---

## 🛠️ Stack Tecnológico

### Software

| Tecnología | Uso |
|---|---|
| **Python 3.8+** | Lenguaje principal del subsistema de visión |
| **PyTorch** | Framework de deep learning para entrenamiento e inferencia |
| **Ultralytics YOLOv8** | Detección de objetos (arándanos) |
| **MobileNetV2** | Clasificación de madurez (transfer learning) |
| **OpenCV** | Procesamiento de imágenes y filtros de color |
| **scikit-learn** | Métricas de evaluación y utilidades |
| **Picamera2** | Interfaz con la cámara de Raspberry Pi |

### Hardware

| Componente | Función |
|---|---|
| **Raspberry Pi 4B** | Unidad de procesamiento de visión |
| **Módulo de Cámara RPi** | Captura de imágenes en tiempo real |
| **Arduino Uno/Nano** | Controlador de riego |
| **Sensor de Humedad Capacitivo v1.2** | Medición de humedad del suelo |
| **TSL2561** | Sensor de luminosidad (lux) |
| **Módulo Relé 5V** | Actuador para la bomba de agua |
| **Bomba de Agua 5V/12V** | Riego del cultivo |

---

## 📂 Estructura del Proyecto

```
ROBOTICA_FINAL-main/
├── README.md                          # Este archivo
├── LICENSE                            # Licencia MIT
├── .gitignore                         # Archivos ignorados por Git
├── requirements.txt                   # Dependencias de Python
├── docs/
│   └── architecture.md                # Documentación de arquitectura
├── vision/
│   ├── README.md                      # Documentación del módulo de visión
│   ├── train_yolo_detector.py         # Entrenamiento del detector YOLO
│   ├── train_mobilenet_classifier.py  # Entrenamiento del clasificador MobileNetV2
│   └── realtime_classifier.py         # Inferencia en tiempo real (Raspberry Pi)
├── firmware/
│   ├── README.md                      # Documentación del módulo de riego
│   └── irrigation_controller/
│       └── irrigation_controller.ino  # Firmware Arduino para riego
└── models/
    └── .gitkeep                       # Placeholder para modelos entrenados
```

---

## 🚀 Inicio Rápido

### Prerrequisitos

- Python 3.8 o superior
- Git
- (Opcional) Raspberry Pi con cámara para inferencia en tiempo real
- (Opcional) Arduino IDE para cargar el firmware de riego

### Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/tu-usuario/ROBOTICA_FINAL-main.git
cd ROBOTICA_FINAL-main

# 2. Crear un entorno virtual
python -m venv venv

# 3. Activar el entorno virtual
# En Windows:
venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate

# 4. Instalar dependencias
pip install -r requirements.txt
```

> [!NOTE]
> La dependencia `picamera2` solo está disponible en Raspberry Pi OS. En otros sistemas operativos se puede omitir sin afectar el entrenamiento.

---

## 📖 Uso

### 1. Entrenamiento del Detector YOLO

Entrena un modelo YOLOv8 Nano para detectar arándanos en imágenes:

```bash
python vision/train_yolo_detector.py --data ./data/data.yaml --epochs 50
```

### 2. Entrenamiento del Clasificador MobileNetV2

Entrena el clasificador de madurez con transfer learning desde ImageNet:

```bash
python vision/train_mobilenet_classifier.py --train-dir ./data/train --valid-dir ./data/valid
```

### 3. Clasificación en Tiempo Real (Raspberry Pi)

Ejecuta la inferencia en tiempo real con la cámara:

```bash
python vision/realtime_classifier.py
```

Opciones disponibles:

```bash
# Sin ventana de visualización (modo headless)
python vision/realtime_classifier.py --no-display

# Con parámetros personalizados
python vision/realtime_classifier.py --conf 0.5 --cam-width 1280 --cam-height 720
```

### 4. Firmware de Riego (Arduino)

1. Abre `firmware/irrigation_controller/irrigation_controller.ino` en el **Arduino IDE**
2. Instala las librerías: `Adafruit Unified Sensor` y `Adafruit TSL2561`
3. Selecciona tu placa (Arduino Uno/Nano) y puerto
4. Carga el sketch al microcontrolador

> Consulta [`firmware/README.md`](firmware/README.md) para detalles de conexión y calibración.

---

## 🔧 Requisitos de Hardware

| Componente | Cantidad | Notas |
|---|---|---|
| Raspberry Pi 4B (4GB+) | 1 | Con fuente de alimentación de 5V/3A |
| Módulo de Cámara v2 | 1 | Compatible con Picamera2 |
| Arduino Uno o Nano | 1 | Con cable USB |
| Sensor de humedad capacitivo v1.2 | 1 | Salida analógica → Pin A4 |
| TSL2561 (sensor de luz) | 1 | Comunicación I2C (SDA/SCL) |
| Módulo relé 5V | 1 | Active-Low → Pin D8 |
| Bomba de agua | 1 | 5V o 12V según diseño |
| Protoboard y cables | — | Para conexiones |

---

## 👨‍💻 Autor

**Jeremy Valentino Avalos Sotelo**

Proyecto desarrollado como parte de un curso de Robótica, integrando visión artificial, aprendizaje profundo y sistemas embebidos para la agricultura de precisión.

---

## 📄 Licencia

Este proyecto está bajo la **Licencia MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.

---

<div align="center">

*Hecho con ❤️ para la agricultura inteligente*

</div>
