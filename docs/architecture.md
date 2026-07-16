# Arquitectura del Sistema Yaku

## Descripción General

**Yaku** está compuesto por dos subsistemas independientes que trabajan en conjunto para el manejo inteligente de cultivos de arándanos:

1. **Subsistema de Visión** — Clasificación de madurez en tiempo real usando deep learning
2. **Subsistema de Riego** — Control automático de irrigación basado en sensores ambientales

---

## Subsistema de Visión

Pipeline completo desde la captura de imagen hasta la clasificación de madurez:

```mermaid
flowchart TD
    A["Picamera2<br/>(640x480 BGR)"] --> B["Captura de Frame"]
    B --> C["YOLOv8 Nano<br/>Detección de Arándanos"]
    C --> D{"Confianza<br/>> 0.4?"}
    D -- No --> Z["Descartado"]
    D -- Sí --> E{"Dentro de<br/>ROI?"}
    E -- No --> Z
    E -- Sí --> F{"Filtro Geométrico<br/>Área: 250-12000 px<br/>Ratio: 0.6-1.4"}
    F -- No --> Z
    F -- Sí --> G{"Filtro de Piel<br/>YCrCb < 50%"}
    G -- No --> Z
    G -- Sí --> H{"Heurísticas de Color<br/>HSV: Sat > 25<br/>Val: 25-240"}
    H -- No --> Z
    H -- Sí --> I["MobileNetV2<br/>Clasificación de Madurez"]
    I --> J{"Probabilidad<br/>> 0.5?"}
    J -- No --> Z
    J -- Sí --> K["Resultado Final"]
    K --> L["🟢 Verde"]
    K --> M["🟡 Intermedio"]
    K --> N["🔵 Maduro"]

    style A fill:#1a1a2e,stroke:#e94560,color:#fff
    style C fill:#1a1a2e,stroke:#0f3460,color:#fff
    style I fill:#1a1a2e,stroke:#0f3460,color:#fff
    style L fill:#2d6a4f,stroke:#40916c,color:#fff
    style M fill:#e9c46a,stroke:#f4a261,color:#000
    style N fill:#264653,stroke:#2a9d8f,color:#fff
    style Z fill:#6c757d,stroke:#495057,color:#fff
```

### Etapas de Filtrado

| Etapa | Método | Propósito |
|-------|--------|-----------|
| **Confianza YOLO** | Umbral > 0.4 | Eliminar detecciones débiles |
| **ROI** | Zona central fija (180-460, 100-380) | Limitar área de interés de la cámara |
| **Filtro Geométrico** | Área: 250-12000 px², Ratio: 0.6-1.4 | Descartar objetos no circulares o de tamaño incorrecto |
| **Filtro de Piel** | Espacio YCrCb, fracción < 50% | Evitar clasificar manos/dedos como frutos |
| **Heurísticas HSV** | Saturación > 25, Valor: 25-240 | Descartar regiones sin color o sobreexpuestas |
| **Probabilidad MobileNet** | Umbral > 0.5 | Solo aceptar clasificaciones seguras |

---

## Subsistema de Riego

Control de irrigación con histéresis de humedad y gating por luz ambiental:

```mermaid
flowchart TD
    A["Sensor Capacitivo v1.2<br/>(Pin A4)"] --> B["Lectura Filtrada<br/>(promedio de 8 muestras)"]
    B --> C{"Clasificación<br/>de Humedad"}
    C --> D["SECO<br/>(valor > 320)"]
    C --> E["INTERMEDIO<br/>(320-370)"]
    C --> F["HÚMEDO<br/>(valor < 370)"]

    G["TSL2561<br/>(I2C)"] --> H["Lectura de Lux<br/>(promedio de 3 muestras)"]
    H --> I{"Luz Válida?<br/>30-4000 lux"}

    D --> J{"Lógica de<br/>Control"}
    E --> J
    F --> J
    I --> J

    J --> K{"¿Suelo SECO<br/>Y luz válida?"}
    K -- Sí --> L["ENCENDER Bomba<br/>(Relé Pin D8)"]
    K -- No --> M{"¿Suelo HÚMEDO<br/>O luz inválida?"}
    M -- Sí --> N["APAGAR Bomba"]
    M -- No --> O["Mantener Estado"]

    L --> P["Bomba de Agua"]
    N --> P

    style A fill:#1a1a2e,stroke:#e94560,color:#fff
    style G fill:#1a1a2e,stroke:#e94560,color:#fff
    style D fill:#e76f51,stroke:#f4a261,color:#fff
    style E fill:#e9c46a,stroke:#f4a261,color:#000
    style F fill:#2a9d8f,stroke:#264653,color:#fff
    style L fill:#2d6a4f,stroke:#40916c,color:#fff
    style N fill:#e63946,stroke:#d62828,color:#fff
    style P fill:#0077b6,stroke:#023e8a,color:#fff
```

### Lógica de Histéresis

La histéresis evita que la bomba se encienda y apague rápidamente cuando el valor de humedad oscila cerca de un umbral:

| Condición | Acción |
|-----------|--------|
| Valor > 320 (SECO) **Y** luz válida | **ENCENDER** bomba |
| Valor < 370 (HÚMEDO) **O** luz inválida | **APAGAR** bomba |
| Zona intermedia (320-370) | **Mantener** estado actual |

### Gating por Luz

El sistema solo permite el riego cuando la luz ambiental está dentro de un rango válido:

- **Muy oscuro** (< 30 lux): No regar → posible horario nocturno
- **Válido** (30 - 4,000 lux): Riego permitido
- **Muy brillante** (> 4,000 lux): No regar → sol directo intenso puede dañar al regar

### Seguridad

- Si el sensor TSL2561 falla, la bomba se **APAGA** por seguridad
- El relé tiene una autoprueba de 600ms al iniciar
- La lectura del sensor de humedad usa promedio de 8 muestras para reducir ruido
