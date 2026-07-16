"""
Entrenamiento del clasificador MobileNetV2 para madurez de arándanos.

Este script entrena un modelo MobileNetV2 (pre-entrenado en ImageNet) con transfer
learning para clasificar arándanos en tres categorías de madurez:
  - Verde: fruto inmaduro
  - Intermedio: fruto en proceso de maduración
  - Maduro: fruto listo para cosecha

El pipeline incluye:
  1. Data augmentation (rotación, crop, flip, color jitter)
  2. Fine-tuning de MobileNetV2
  3. Evaluación con classification report y confusion matrix
  4. Exportación del modelo entrenado (.pth)

Uso:
    python train_mobilenet_classifier.py --train-dir ./data/train --valid-dir ./data/valid
    python train_mobilenet_classifier.py --epochs 30 --batch-size 16 --lr 0.0005

Autor: Jeremy Valentino Avalos Sotelo
"""

import argparse
import logging
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, models, transforms
from sklearn.metrics import classification_report, confusion_matrix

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
# Transformaciones de datos
# ==============================================================================
def get_train_transforms(img_size: int) -> transforms.Compose:
    """Transformaciones de entrenamiento con data augmentation."""
    return transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.RandomRotation(30),
        transforms.RandomResizedCrop(img_size, scale=(0.75, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.3),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


def get_valid_transforms(img_size: int) -> transforms.Compose:
    """Transformaciones de validación (sin augmentation)."""
    return transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


# ==============================================================================
# Entrenamiento
# ==============================================================================
def train(
    model: nn.Module,
    train_loader: DataLoader,
    criterion: nn.Module,
    optimizer: optim.Optimizer,
    device: torch.device,
    epochs: int,
) -> nn.Module:
    """
    Entrena el modelo MobileNetV2 por un número determinado de épocas.

    Args:
        model: Modelo MobileNetV2 con la última capa adaptada.
        train_loader: DataLoader con las imágenes de entrenamiento.
        criterion: Función de pérdida (CrossEntropyLoss).
        optimizer: Optimizador (Adam).
        device: Dispositivo de cómputo (CPU/GPU).
        epochs: Número de épocas de entrenamiento.

    Returns:
        Modelo entrenado.
    """
    for epoch in range(epochs):
        model.train()
        running_loss = 0.0

        for imgs, labels in train_loader:
            imgs, labels = imgs.to(device), labels.to(device)

            optimizer.zero_grad()
            outputs = model(imgs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item()

        avg_loss = running_loss / len(train_loader)
        logger.info(f"Epoch {epoch + 1}/{epochs}, Loss: {avg_loss:.4f}")

    return model


# ==============================================================================
# Evaluación
# ==============================================================================
def evaluate(
    model: nn.Module,
    valid_loader: DataLoader,
    device: torch.device,
    class_names: list[str],
) -> None:
    """
    Evalúa el modelo en el conjunto de validación e imprime métricas.

    Args:
        model: Modelo entrenado.
        valid_loader: DataLoader con las imágenes de validación.
        device: Dispositivo de cómputo (CPU/GPU).
        class_names: Lista de nombres de las clases.
    """
    model.eval()
    y_true: list[int] = []
    y_pred: list[int] = []

    with torch.no_grad():
        for imgs, labels in valid_loader:
            imgs = imgs.to(device)
            outputs = model(imgs)
            preds = torch.argmax(outputs, dim=1).cpu().numpy()

            y_pred.extend(preds)
            y_true.extend(labels.numpy())

    print("\n" + "=" * 60)
    print("REPORTE DE CLASIFICACIÓN")
    print("=" * 60)
    print(classification_report(y_true, y_pred, target_names=class_names))

    print("MATRIZ DE CONFUSIÓN")
    print("-" * 40)
    print(confusion_matrix(y_true, y_pred))
    print()


# ==============================================================================
# CLI y punto de entrada
# ==============================================================================
def parse_args() -> argparse.Namespace:
    """Parsea los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Entrenamiento de MobileNetV2 para clasificación de madurez de arándanos",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Rutas de datos
    parser.add_argument(
        "--train-dir",
        type=str,
        default="./data/train",
        help="Ruta al directorio de entrenamiento (estructura ImageFolder)",
    )
    parser.add_argument(
        "--valid-dir",
        type=str,
        default="./data/valid",
        help="Ruta al directorio de validación (estructura ImageFolder)",
    )

    # Hiperparámetros
    parser.add_argument("--img-size", type=int, default=224, help="Tamaño de imagen (px)")
    parser.add_argument("--batch-size", type=int, default=32, help="Tamaño de batch")
    parser.add_argument("--epochs", type=int, default=25, help="Número de épocas")
    parser.add_argument("--num-classes", type=int, default=3, help="Número de clases")
    parser.add_argument("--lr", type=float, default=1e-4, help="Learning rate")

    # Salida
    parser.add_argument(
        "--output",
        type=str,
        default="mobilenet_blueberry.pth",
        help="Ruta de salida para los pesos del modelo",
    )

    return parser.parse_args()


def main() -> None:
    """Punto de entrada principal del script de entrenamiento."""
    args = parse_args()

    # ---- Dispositivo ----
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Usando dispositivo: {device}")
    if device.type == "cuda":
        logger.info(f"GPU detectada: {torch.cuda.get_device_name(0)}")

    # ---- Datasets ----
    train_tf = get_train_transforms(args.img_size)
    valid_tf = get_valid_transforms(args.img_size)

    train_ds = datasets.ImageFolder(args.train_dir, transform=train_tf)
    valid_ds = datasets.ImageFolder(args.valid_dir, transform=valid_tf)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    valid_loader = DataLoader(valid_ds, batch_size=args.batch_size, shuffle=False)

    logger.info(f"Clases detectadas: {train_ds.classes}")
    logger.info(f"Imágenes de entrenamiento: {len(train_ds)}")
    logger.info(f"Imágenes de validación: {len(valid_ds)}")

    # ---- Modelo ----
    model = models.mobilenet_v2(weights="IMAGENET1K_V1")
    model.classifier[1] = nn.Linear(model.last_channel, args.num_classes)
    model = model.to(device)
    logger.info("MobileNetV2 cargado con pesos pre-entrenados de ImageNet")

    # ---- Entrenamiento ----
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=args.lr)

    logger.info(f"Iniciando entrenamiento: {args.epochs} épocas, lr={args.lr}")
    model = train(model, train_loader, criterion, optimizer, device, args.epochs)

    # ---- Evaluación ----
    logger.info("Evaluando modelo en conjunto de validación...")
    evaluate(model, valid_loader, device, train_ds.classes)

    # ---- Guardar modelo ----
    output_path = Path(args.output)
    torch.save(model.state_dict(), output_path)
    logger.info(f"Modelo guardado en: {output_path}")


if __name__ == "__main__":
    main()
