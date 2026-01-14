import torch
import torch.nn as nn
import torch.optim as optim
from torchvision import models, transforms, datasets
from torch.utils.data import DataLoader
from sklearn.metrics import classification_report, confusion_matrix
import numpy as np
import os

# ===============================
# CONFIGURACIÓN
# ===============================
train_dir = r"C:\Users\Jeremy\Documents\CICLO 2025-2\robotica\archive_1\Blueberry_maturiety\train"
valid_dir = r"C:\Users\Jeremy\Documents\CICLO 2025-2\robotica\archive_1\Blueberry_maturiety\valid"

IMG_SIZE = 224
BATCH = 32
EPOCHS = 25
NUM_CLASSES = 3

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Usando dispositivo:", device)
if device.type == "cuda":
    print("GPU detectada:", torch.cuda.get_device_name(0))

# ===============================
# DATA AUGMENTATION
# ===============================
train_tf = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.RandomRotation(30),
    transforms.RandomResizedCrop(IMG_SIZE, scale=(0.75, 1.0)),
    transforms.RandomHorizontalFlip(),
    transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.3),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406],
                         [0.229, 0.224, 0.225])
])

valid_tf = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406],
                         [0.229, 0.224, 0.225])
])

# ===============================
# DATASET LOADERS
# ===============================
train_ds = datasets.ImageFolder(train_dir, transform=train_tf)
valid_ds = datasets.ImageFolder(valid_dir, transform=valid_tf)

train_loader = DataLoader(train_ds, batch_size=BATCH, shuffle=True)
valid_loader = DataLoader(valid_ds, batch_size=BATCH, shuffle=False)

print("📌 Clases detectadas:", train_ds.classes)

# ===============================
# MODELO — MobileNetV2 (pretrained)
# ===============================
model = models.mobilenet_v2(weights="IMAGENET1K_V1")

# Reemplazar la última capa
model.classifier[1] = nn.Linear(model.last_channel, NUM_CLASSES)
model = model.to(device)

# ===============================
# OPTIMIZADOR + LOSS
# ===============================
criterion = nn.CrossEntropyLoss()
optimizer = optim.Adam(model.parameters(), lr=1e-4)

# ===============================
# ENTRENAMIENTO
# ===============================
for epoch in range(EPOCHS):
    model.train()
    running_loss = 0

    for imgs, labels in train_loader:
        imgs, labels = imgs.to(device), labels.to(device)

        optimizer.zero_grad()
        outputs = model(imgs)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()

        running_loss += loss.item()

    print(f"Epoch {epoch+1}/{EPOCHS}, Loss: {running_loss/len(train_loader):.4f}")

# ===============================
# EVALUACIÓN
# ===============================
model.eval()
y_true = []
y_pred = []

with torch.no_grad():
    for imgs, labels in valid_loader:
        imgs = imgs.to(device)
        outputs = model(imgs)
        preds = torch.argmax(outputs, dim=1).cpu().numpy()

        y_pred.extend(preds)
        y_true.extend(labels.numpy())

print("\n📊 Classification Report:")
print(classification_report(y_true, y_pred, target_names=train_ds.classes))

print("\n📊 Confusion Matrix:")
print(confusion_matrix(y_true, y_pred))

# ===============================
# GUARDAR MODELO
# ===============================
torch.save(model.state_dict(), "mobilenet_blueberry.pth")
print("\n💾 Modelo guardado como mobilenet_blueberry.pth")
