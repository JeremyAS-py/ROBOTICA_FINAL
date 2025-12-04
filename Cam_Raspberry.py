import time
from pathlib import Path

import cv2
import torch
import torch.nn as nn
from torchvision import models, transforms
from ultralytics import YOLO
from PIL import Image
from picamera2 import Picamera2

# ============================
# CONFIG
# ============================
BASE_DIR = Path(__file__).resolve().parent
USE_DISPLAY = True

NUM_CLASSES = 3
CLASS_NAMES = ["Verde", "Intermedio", "Maduro"]

# YOLO
CONF_YOLO = 0.4
IMG_SIZE = 320

ANCHO_CAM = 640
ALTO_CAM = 480

# ---- Filtros geométricos ----
MIN_AREA = 250
MAX_AREA = 12000
MIN_RATIO = 0.6   # un poco más “circular”
MAX_RATIO = 1.4

# ---- Filtro de probabilidad de MobileNet ----
MIN_MOBILENET_PROB = 0.5   # más exigente

# ---- Filtros de color (HSV) ----
MIN_SAT = 25
MIN_VAL = 25
MAX_VAL = 240

# ---- Filtro de piel ----
MAX_SKIN_FRACTION = 0.5   # más estricto con manos/cara

# ---- ROI (zona fija donde colocas el fruto) ----
ROI_ENABLED = True
# Ajusta estos valores según tu cámara; ahora es una ventana central
ROI_X_MIN, ROI_X_MAX = 180, 460
ROI_Y_MIN, ROI_Y_MAX = 100, 380

# ============================
# DISPOSITIVO
# ============================
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Usando dispositivo:", device)

# ============================
# CARGAR YOLO
# ============================
yolo_weights = BASE_DIR / "best.pt"
print("Cargando YOLO desde:", yolo_weights)
yolo_model = YOLO(str(yolo_weights))

# ============================
# CARGAR MobileNet
# ============================
mobilenet = models.mobilenet_v2(weights=None)
mobilenet.classifier[1] = nn.Linear(mobilenet.last_channel, NUM_CLASSES)

state_path = BASE_DIR / "mobilenet_blueberry.pth"
print("Cargando MobileNet desde:", state_path)
state_dict = torch.load(state_path, map_location=device)
mobilenet.load_state_dict(state_dict)
mobilenet.to(device)
mobilenet.eval()
print("? MobileNet cargado")

# ============================
# TRANSFORM DE CROP
# ============================
crop_tf = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225],
    )
])


def clasificar_madurez(crop_bgr):
    crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(crop_rgb)
    tensor = crop_tf(pil_img).unsqueeze(0).to(device)

    with torch.no_grad():
        logits = mobilenet(tensor)
        probs = torch.softmax(logits, dim=1)[0]
        idx = int(torch.argmax(probs).item())
        prob = float(probs[idx].item())

    return CLASS_NAMES[idx], prob


# ============================
# FUNCIONES DE FILTRO EXTRA
# ============================
def is_inside_roi(x1, y1, x2, y2):
    if not ROI_ENABLED:
        return True
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2
    return (ROI_X_MIN <= cx <= ROI_X_MAX) and (ROI_Y_MIN <= cy <= ROI_Y_MAX)


def skin_fraction(crop_bgr):
    ycrcb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2YCrCb)
    lower = (0, 135, 85)
    upper = (255, 180, 135)
    mask = cv2.inRange(ycrcb, lower, upper)
    return mask.mean() / 255.0


def passes_color_heuristics(crop_bgr):
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    mean_s = float(s.mean())
    mean_v = float(v.mean())
    if mean_s < MIN_SAT:
        return False
    if mean_v < MIN_VAL or mean_v > MAX_VAL:
        return False
    return True


# ============================
# CÁMARA (Picamera2)
# ============================
print("Creando objeto Picamera2...")
picam = Picamera2()
config = picam.create_preview_configuration(
    main={"size": (ANCHO_CAM, ALTO_CAM), "format": "BGR888"},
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

print("\n?? Yaku tiempo real (ROI) iniciado. Ctrl+C para salir.\n")

try:
    while True:
        frame = picam.capture_array()

        results = yolo_model(frame, imgsz=IMG_SIZE, verbose=False)[0]

        conteo = {"Verde": 0, "Intermedio": 0, "Maduro": 0}
        draw_img = frame.copy()

        # Dibujar ROI para que veas dónde poner el arándano
        if USE_DISPLAY and ROI_ENABLED:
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

            if conf_det < CONF_YOLO:
                continue

            if not is_inside_roi(x1, y1, x2, y2):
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

            label_madurez, prob_madurez = clasificar_madurez(crop)
            if prob_madurez < MIN_MOBILENET_PROB:
                continue

            conteo[label_madurez] += 1

            if USE_DISPLAY:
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

        if USE_DISPLAY:
            cv2.imshow("Yaku tiempo real (ROI)", draw_img)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

except KeyboardInterrupt:
    print("\n?? Interrumpido con Ctrl+C")

finally:
    picam.stop()
    if USE_DISPLAY:
        cv2.destroyAllWindows()
