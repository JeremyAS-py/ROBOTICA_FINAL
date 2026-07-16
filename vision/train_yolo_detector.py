"""
Entrenamiento del detector YOLOv8 para detección de arándanos.

Este módulo entrena un modelo YOLOv8 (nano) para detectar arándanos en imágenes,
utilizando transfer learning desde pesos preentrenados de COCO. El detector entrenado
se utiliza como primera etapa del pipeline de clasificación de madurez del proyecto Yaku.

Uso típico:
    python train_yolo_detector.py --data ./data/data.yaml --epochs 50 --device 0
"""

import argparse
import logging
from pathlib import Path

from ultralytics import YOLO

# ---------------------------------------------------------------------------
# Configuración de logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Valores por defecto
# ---------------------------------------------------------------------------
DEFAULT_MODEL: str = "yolov8n.pt"
DEFAULT_DATA: str = "./data/data.yaml"
DEFAULT_EPOCHS: int = 50
DEFAULT_IMGSZ: int = 512
DEFAULT_BATCH: int = 8
DEFAULT_DEVICE: str = "0"
DEFAULT_WORKERS: int = 0
DEFAULT_LR0: float = 0.0025
DEFAULT_PATIENCE: int = 10
DEFAULT_OPTIMIZER: str = "Adam"


def parse_args() -> argparse.Namespace:
    """Parsea los argumentos de línea de comandos para el entrenamiento."""
    parser = argparse.ArgumentParser(
        description="Entrena un detector YOLOv8 para detección de arándanos.",
    )

    # --- Rutas y modelo base ---
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"Pesos base del modelo YOLOv8 (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--data",
        type=str,
        default=DEFAULT_DATA,
        help=f"Ruta al archivo data.yaml del dataset (default: {DEFAULT_DATA}).",
    )

    # --- Hiperparámetros de entrenamiento ---
    parser.add_argument(
        "--epochs",
        type=int,
        default=DEFAULT_EPOCHS,
        help=f"Número de épocas de entrenamiento (default: {DEFAULT_EPOCHS}).",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=DEFAULT_IMGSZ,
        help=f"Tamaño de imagen de entrada en píxeles (default: {DEFAULT_IMGSZ}).",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=DEFAULT_BATCH,
        help=f"Tamaño del batch (default: {DEFAULT_BATCH}).",
    )
    parser.add_argument(
        "--lr0",
        type=float,
        default=DEFAULT_LR0,
        help=f"Tasa de aprendizaje inicial (default: {DEFAULT_LR0}).",
    )
    parser.add_argument(
        "--patience",
        type=int,
        default=DEFAULT_PATIENCE,
        help=f"Épocas sin mejora antes de early stopping (default: {DEFAULT_PATIENCE}).",
    )
    parser.add_argument(
        "--optimizer",
        type=str,
        default=DEFAULT_OPTIMIZER,
        choices=["SGD", "Adam", "AdamW"],
        help=f"Optimizador a utilizar (default: {DEFAULT_OPTIMIZER}).",
    )

    # --- Hardware y rendimiento ---
    parser.add_argument(
        "--device",
        type=str,
        default=DEFAULT_DEVICE,
        help=f"Dispositivo CUDA o 'cpu' (default: {DEFAULT_DEVICE}).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"Número de workers para DataLoader (default: {DEFAULT_WORKERS}).",
    )

    # --- Aumentación de datos ---
    parser.add_argument(
        "--mosaic",
        type=float,
        default=0.0,
        help="Probabilidad de aumentación mosaic (default: 0.0).",
    )
    parser.add_argument(
        "--mixup",
        type=float,
        default=0.0,
        help="Probabilidad de aumentación mixup (default: 0.0).",
    )
    parser.add_argument(
        "--cache",
        action="store_true",
        default=False,
        help="Cachear imágenes en RAM para acelerar entrenamiento.",
    )

    return parser.parse_args()


def train(args: argparse.Namespace) -> None:
    """Ejecuta el entrenamiento del detector YOLOv8 con los parámetros dados.

    Args:
        args: Argumentos parseados de la línea de comandos.
    """
    logger.info("Cargando modelo base: %s", args.model)
    model = YOLO(args.model)

    data_path = Path(args.data).resolve()
    logger.info("Dataset: %s", data_path)
    logger.info(
        "Configuración → epochs=%d | imgsz=%d | batch=%d | lr0=%.4f | optimizer=%s",
        args.epochs,
        args.imgsz,
        args.batch,
        args.lr0,
        args.optimizer,
    )

    model.train(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        mosaic=args.mosaic,
        mixup=args.mixup,
        cache=args.cache,
        lr0=args.lr0,
        patience=args.patience,
        optimizer=args.optimizer,
    )

    logger.info("Entrenamiento completado exitosamente.")


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    args = parse_args()
    train(args)
