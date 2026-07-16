"""
Clasificador de madurez de arándanos en tiempo real — Pipeline de inferencia.

Este script ejecuta el pipeline completo de detección y clasificación de arándanos
en tiempo real usando una Raspberry Pi con cámara (Picamera2):

  1. Captura de video en vivo (640x480)
  2. Detección de arándanos con YOLOv8
  3. Filtrado multi-etapa (geométrico, piel, color HSV)
  4. Clasificación de madurez con MobileNetV2
  5. Visualización con bounding boxes y etiquetas

Categorías de madurez:
  - Verde: fruto inmaduro
  - Intermedio: fruto en proceso de maduración
  - Maduro: fruto listo para cosecha

Uso:
    python realtime_classifier.py
    python realtime_classifier.py --yolo-weights ../models/best.pt --no-display
    python realtime_classifier.py --conf 0.5 --cam-width 1280 --cam-height 720

Autor: Jeremy Valentino Avalos Sotelo
"""

import argparse
import logging
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms
from ultralytics import YOLO

# Picamera2 solo disponible en Raspberry Pi
try:
    from picamera2 import Picamera2
    PICAMERA_AVAILABLE = True
except ImportError:
    PICAMERA_AVAILABLE = False

# ==============================================================================
# Configuración de logging
# ==============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ==============================================================================
# Constantes del clasificador
# ==============================================================================
NUM_CLASSES = 3
CLASS_NAMES = ["Verde", "Intermedio", "Maduro"]

# ---- Filtros geométricos ----
MIN_AREA = 250        # Área mínima del bounding box (px²)
MAX_AREA = 12000      # Área máxima del bounding box (px²)
MIN_RATIO = 0.6       # Ratio mínimo ancho/alto (forma circular)
MAX_RATIO = 1.4       # Ratio máximo ancho/alto (forma circular)

# ---- Filtro de probabilidad de MobileNet ----
MIN_MOBILENET_PROB = 0.5  # Probabilidad mínima para aceptar clasificación

# ---- Filtros de color (espacio HSV) ----
MIN_SAT = 25          # Saturación mínima (descarta gris/blanco)
MIN_VAL = 25          # Valor mínimo (descarta negro/muy oscuro)
MAX_VAL = 240         # Valor máximo (descarta sobreexposición)

# ---- Filtro de piel ----
MAX_SKIN_FRACTION = 0.5  # Fracción máxima de píxeles de piel permitida

# ---- Región de interés (ROI) ----
ROI_X_MIN, ROI_X_MAX = 180, 460
ROI_Y_MIN, ROI_Y_MAX = 100, 380

# ==============================================================================
# Transformación para crops de MobileNet
# ==============================================================================
CROP_TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])


# ==============================================================================
# Funciones de filtrado
# ==============================================================================
def is_inside_roi(x1: int, y1: int, x2: int, y2: int, roi_enabled: bool) -> bool:
    """
    Verifica si el centro del bounding box está dentro de la región de interés.

    Args:
        x1, y1, x2, y2: Coordenadas del bounding box.
        roi_enabled: Si la ROI está habilitada.

    Returns:
        True si el centro está dentro de la ROI o si la ROI está deshabilitada.
    """
    if not roi_enabled:
        return True
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2
    return (ROI_X_MIN <= cx <= ROI_X_MAX) and (ROI_Y_MIN <= cy <= ROI_Y_MAX)


def skin_fraction(crop_bgr: np.ndarray) -> float:
    """
    Calcula la fracción de píxeles que corresponden a piel humana.

    Utiliza el espacio de color YCrCb para detectar tonos de piel,
    evitando clasificar manos o dedos como frutos.

    Args:
        crop_bgr: Imagen recortada en formato BGR.

    Returns:
        Fracción de píxeles de piel (0.0 a 1.0).
    """
    ycrcb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2YCrCb)
    lower = (0, 135, 85)
    upper = (255, 180, 135)
    mask = cv2.inRange(ycrcb, lower, upper)
    return mask.mean() / 255.0


def passes_color_heuristics(crop_bgr: np.ndarray) -> bool:
    """
    Verifica que el crop tenga características de color válidas en HSV.

    Descarta regiones sin color (grises), muy oscuras o sobreexpuestas
    que probablemente no sean arándanos.

    Args:
        crop_bgr: Imagen recortada en formato BGR.

    Returns:
        True si las heurísticas de color pasan.
    """
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    _h, s, v = cv2.split(hsv)
    mean_s = float(s.mean())
    mean_v = float(v.mean())
    if mean_s < MIN_SAT:
        return False
    if mean_v < MIN_VAL or mean_v > MAX_VAL:
        return False
    return True


def clasificar_madurez(
    crop_bgr: np.ndarray,
    mobilenet: nn.Module,
    device: torch.device,
) -> tuple[str, float]:
    """
    Clasifica el nivel de madurez de un arándano usando MobileNetV2.

    Args:
        crop_bgr: Imagen recortada del arándano en formato BGR.
        mobilenet: Modelo MobileNetV2 cargado.
        device: Dispositivo de cómputo (CPU/GPU).

    Returns:
        Tupla (nombre_clase, probabilidad).
    """
    crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(crop_rgb)
    tensor = CROP_TRANSFORM(pil_img).unsqueeze(0).to(device)

    with torch.no_grad():
        logits = mobilenet(tensor)
        probs = torch.softmax(logits, dim=1)[0]
        idx = int(torch.argmax(probs).item())
        prob = float(probs[idx].item())

    return CLASS_NAMES[idx], prob


# ==============================================================================
# Carga de modelos
# ==============================================================================
def load_models(
    yolo_weights: Path,
    mobilenet_weights: Path,
    device: torch.device,
) -> tuple:
    """
    Carga los modelos YOLO y MobileNetV2.

    Args:
        yolo_weights: Ruta a los pesos YOLO (.pt).
        mobilenet_weights: Ruta a los pesos MobileNet (.pth).
        device: Dispositivo de cómputo.

    Returns:
        Tupla (yolo_model, mobilenet_model).
    """
    logger.info(f"Cargando YOLO desde: {yolo_weights}")
    yolo_model = YOLO(str(yolo_weights))

    logger.info(f"Cargando MobileNetV2 desde: {mobilenet_weights}")
    mobilenet = models.mobilenet_v2(weights=None)
    mobilenet.classifier[1] = nn.Linear(mobilenet.last_channel, NUM_CLASSES)
    state_dict = torch.load(mobilenet_weights, map_location=device)
    mobilenet.load_state_dict(state_dict)
    mobilenet.to(device)
    mobilenet.eval()
    logger.info("MobileNetV2 cargado correctamente")

    return yolo_model, mobilenet


# ==============================================================================
# Bucle principal de inferencia
# ==============================================================================
def main() -> None:
    """Punto de entrada principal: configura cámara y ejecuta el bucle de inferencia."""
    args = parse_args()

    # ---- Verificar Picamera2 ----
    if not PICAMERA_AVAILABLE:
        logger.error(
            "Picamera2 no está disponible. Este script requiere una Raspberry Pi "
            "con cámara. Instala picamera2: sudo apt install python3-picamera2"
        )
        return

    # ---- Dispositivo ----
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Usando dispositivo: {device}")

    # ---- Cargar modelos ----
    base_dir = Path(__file__).resolve().parent
    yolo_weights = Path(args.yolo_weights) if args.yolo_weights else base_dir / "best.pt"
    mobilenet_weights = (
        Path(args.mobilenet_weights)
        if args.mobilenet_weights
        else base_dir / "mobilenet_blueberry.pth"
    )

    yolo_model, mobilenet = load_models(yolo_weights, mobilenet_weights, device)

    use_display = not args.no_display
    roi_enabled = not args.no_roi

    # ---- Configurar cámara ----
    logger.info("Inicializando Picamera2...")
    picam = Picamera2()
    config = picam.create_preview_configuration(
        main={"size": (args.cam_width, args.cam_height), "format": "BGR888"},
    )
    picam.configure(config)
    picam.start()
    time.sleep(1)

    picam.set_controls({
        "AwbEnable": True,
        "Brightness": 0.15,
        "Contrast": 1.0,
        "Saturation": 1.1,
    })

    logger.info(f"Cámara iniciada: {args.cam_width}x{args.cam_height}")
    logger.info(f"Visualización: {'Sí' if use_display else 'No'}")
    logger.info(f"ROI: {'Habilitada' if roi_enabled else 'Deshabilitada'}")
    logger.info("Yaku tiempo real iniciado. Presiona 'q' o Ctrl+C para salir.\n")

    # ---- Bucle de inferencia ----
    try:
        while True:
            frame = picam.capture_array()
            results = yolo_model(frame, imgsz=args.img_size, verbose=False)[0]

            conteo = {"Verde": 0, "Intermedio": 0, "Maduro": 0}
            draw_img = frame.copy()

            # Dibujar ROI
            if use_display and roi_enabled:
                cv2.rectangle(
                    draw_img,
                    (ROI_X_MIN, ROI_Y_MIN),
                    (ROI_X_MAX, ROI_Y_MAX),
                    (255, 255, 0),
                    1,
                )

            for box in results.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                conf_det = float(box.conf[0])

                # ---- Pipeline de filtrado ----
                if conf_det < args.conf:
                    continue

                if not is_inside_roi(x1, y1, x2, y2, roi_enabled):
                    continue

                w = x2 - x1
                h = y2 - y1
                area = w * h
                ratio = w / h if h > 0 else 0.0

                if area < MIN_AREA or area > MAX_AREA:
                    continue
                if ratio < MIN_RATIO or ratio > MAX_RATIO:
                    continue

                crop = frame[y1:y2, x1:x2]
                if crop.size == 0:
                    continue

                if skin_fraction(crop) > MAX_SKIN_FRACTION:
                    continue

                if not passes_color_heuristics(crop):
                    continue

                label_madurez, prob_madurez = clasificar_madurez(crop, mobilenet, device)
                if prob_madurez < MIN_MOBILENET_PROB:
                    continue

                conteo[label_madurez] += 1

                # ---- Visualización ----
                if use_display:
                    color = (60, 255, 60)
                    cv2.rectangle(draw_img, (x1, y1), (x2, y2), color, 1)

                    text = f"{label_madurez} {prob_madurez:.2f}"
                    (tw, th), _ = cv2.getTextSize(
                        text, cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1
                    )
                    y_text = max(y1 - th - 4, 0)

                    cv2.rectangle(
                        draw_img,
                        (x1, y_text),
                        (x1 + tw + 6, y_text + th + 4),
                        color,
                        -1,
                    )
                    cv2.putText(
                        draw_img,
                        text,
                        (x1 + 3, y_text + th),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        (0, 0, 0),
                        1,
                        cv2.LINE_AA,
                    )

            total = sum(conteo.values())
            ts = time.strftime("%H:%M:%S")
            print(f"[{ts}] Frame -> total: {total} | {conteo}")

            if use_display:
                cv2.imshow("Yaku - Clasificador en Tiempo Real", draw_img)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    except KeyboardInterrupt:
        logger.info("Interrumpido con Ctrl+C")

    finally:
        picam.stop()
        if use_display:
            cv2.destroyAllWindows()
        logger.info("Cámara detenida. Recursos liberados.")


# ==============================================================================
# Argumentos CLI
# ==============================================================================
def parse_args() -> argparse.Namespace:
    """Parsea los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Clasificador de madurez de arándanos en tiempo real (Raspberry Pi)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Rutas de modelos
    parser.add_argument(
        "--yolo-weights",
        type=str,
        default=None,
        help="Ruta a los pesos YOLO (.pt). Por defecto: ./best.pt",
    )
    parser.add_argument(
        "--mobilenet-weights",
        type=str,
        default=None,
        help="Ruta a los pesos MobileNet (.pth). Por defecto: ./mobilenet_blueberry.pth",
    )

    # Parámetros de detección
    parser.add_argument("--conf", type=float, default=0.4, help="Confianza mínima YOLO")
    parser.add_argument("--img-size", type=int, default=320, help="Tamaño de imagen YOLO")

    # Parámetros de cámara
    parser.add_argument("--cam-width", type=int, default=640, help="Ancho de cámara (px)")
    parser.add_argument("--cam-height", type=int, default=480, help="Alto de cámara (px)")

    # Opciones de visualización
    parser.add_argument("--no-display", action="store_true", help="Desactivar ventana de visualización")
    parser.add_argument("--no-roi", action="store_true", help="Desactivar región de interés (ROI)")

    return parser.parse_args()


if __name__ == "__main__":
    main()
