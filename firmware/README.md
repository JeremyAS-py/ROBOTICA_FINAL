# ⚙️ Firmware — Controlador de Riego Inteligente

Firmware para Arduino que controla una bomba de agua de forma automática, basándose en la humedad del suelo y la luminosidad ambiental.

## Descripción

El controlador de riego implementa:

- **Lectura de humedad** del suelo mediante sensor capacitivo v1.2
- **Lectura de luminosidad** ambiental con sensor TSL2561 (I2C)
- **Lógica de histéresis** para evitar encendidos/apagados rápidos
- **Gating por luz** como medida de seguridad
- **Autoprueba** del relé al iniciar

---

## Hardware Requerido

| Componente | Modelo | Pin / Conexión |
|---|---|---|
| Microcontrolador | Arduino Uno o Nano | — |
| Sensor de humedad | Capacitivo v1.2 | A4 (analógico) |
| Sensor de luz | TSL2561 | I2C (SDA → A4, SCL → A5) |
| Módulo relé | 5V Active-Low | D8 (digital) |
| Bomba de agua | 5V o 12V | Conectada via relé |
| Fuente de alimentación | Según bomba | — |

## Diagrama de Conexiones

```
Arduino Uno/Nano
    ┌──────────────────┐
    │                  │
    │  A4 ◄──────────── Sensor Humedad Capacitivo v1.2 (señal)
    │                  │
    │  A4 (SDA) ◄────── TSL2561 SDA
    │  A5 (SCL) ◄────── TSL2561 SCL
    │                  │
    │  D8 ─────────────► Módulo Relé (IN)
    │                  │
    │  5V ─────────────► VCC (sensores + relé)
    │  GND ────────────► GND (sensores + relé)
    │                  │
    └──────────────────┘

    Módulo Relé ──── COM/NO ──── Bomba de Agua ──── Fuente
```

> **Nota:** El sensor de humedad y el TSL2561 comparten el pin A4. El sensor de humedad usa lectura analógica y el TSL2561 usa el protocolo I2C, por lo que pueden coexistir. Si hay conflictos, mueve el sensor de humedad a otro pin analógico (A0-A3).

---

## Cómo Cargar el Firmware

1. Abre el **Arduino IDE** (v1.8+ o v2.x)
2. Instala las librerías necesarias:
   - `Adafruit Unified Sensor` (desde el Library Manager)
   - `Adafruit TSL2561` (desde el Library Manager)
3. Abre `irrigation_controller/irrigation_controller.ino`
4. Selecciona tu placa: **Herramientas → Placa → Arduino Uno** (o Nano)
5. Selecciona el puerto: **Herramientas → Puerto → COMx**
6. Haz clic en **Subir** (⬆️)
7. Abre el **Monitor Serial** a **9600 baudios** para ver el estado

---

## Configuración

Los siguientes parámetros son ajustables directamente en el código:

| Parámetro | Valor Default | Descripción |
|---|---|---|
| `UMBRAL_HUMEDO` | `370` | Lectura por debajo de la cual se considera suelo húmedo (apagar bomba) |
| `UMBRAL_SECO` | `320` | Lectura por encima de la cual se considera suelo seco (encender bomba) |
| `LUX_MIN` | `30.0` | Luminosidad mínima para permitir riego (lux) |
| `LUX_MAX` | `4000.0` | Luminosidad máxima para permitir riego (lux) |
| `RELAY_ACTIVE_LOW` | `true` | `true` si el relé se activa con señal LOW |

### Lógica de Histéresis

```
    APAGAR bomba ◄── [< 370 HÚMEDO] ──── [370...320 INTERMEDIO] ──── [> 320 SECO] ──► ENCENDER bomba
                                              (mantener estado)
```

La banda entre `UMBRAL_SECO` (320) y `UMBRAL_HUMEDO` (370) crea una zona muerta donde la bomba mantiene su estado actual, evitando oscilaciones.

---

## Calibración del Sensor de Humedad

1. **Sensor en aire (seco):** Anota la lectura del monitor serial → Este es tu valor "más seco"
2. **Sensor en agua (saturado):** Anota la lectura → Este es tu valor "más húmedo"
3. Ajusta `UMBRAL_SECO` y `UMBRAL_HUMEDO` según tus lecturas:
   - `UMBRAL_SECO` debe estar cerca del valor "seco" (valor alto)
   - `UMBRAL_HUMEDO` debe estar cerca del valor "húmedo" (valor bajo)
   - Deja una diferencia de al menos 30-50 unidades entre ambos umbrales

---

## Ejemplo de Salida Serial

```
=== YAKU - CONTROLADOR DE RIEGO INTELIGENTE ===
  Rele activo en bajo: SI
  PUMP_ON  = LOW
  PUMP_OFF = HIGH
  Umbral humedo: 370
  Umbral seco:   320
  Lux min: 30.0
  Lux max: 4000.0
Autoprueba rele: ON 600 ms -> OFF
Sistema listo. Iniciando ciclo de monitoreo...

Suelo: 425 | Estado: SECO | Lux: 250.3 (VALIDO) | Bomba: OFF
  >> Bomba ENCENDIDA (suelo seco y luz valida)
Suelo: 380 | Estado: INTERMEDIO | Lux: 245.7 (VALIDO) | Bomba: ON
Suelo: 350 | Estado: HUMEDO | Lux: 240.1 (VALIDO) | Bomba: ON
  >> Bomba APAGADA (humedad suficiente o luz fuera de rango)
Suelo: 355 | Estado: INTERMEDIO | Lux: 238.4 (VALIDO) | Bomba: OFF
```

---

## Dependencias (Librerías Arduino)

| Librería | Versión | Instalación |
|---|---|---|
| `Adafruit Unified Sensor` | ≥1.1.0 | Library Manager → buscar "Adafruit Unified Sensor" |
| `Adafruit TSL2561` | ≥1.1.0 | Library Manager → buscar "Adafruit TSL2561" |

---

## Estructura del Módulo

```
firmware/
├── README.md                           # Este archivo
└── irrigation_controller/
    └── irrigation_controller.ino       # Firmware principal
```
