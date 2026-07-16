// ===========================================================================
//  Yaku - Controlador de Riego Inteligente
// ===========================================================================
//
//  Descripcion:
//    Controla una bomba de agua basandose en la humedad del suelo (sensor
//    capacitivo v1.2) y la luz ambiental (TSL2561). Implementa histeresis
//    para evitar oscilaciones y gating por luz como medida de seguridad.
//
//  Autor:    Jeremy Valentino Avalos Sotelo
//  Hardware: Arduino UNO/Nano
//
//  Conexiones:
//    - Sensor de humedad capacitivo v1.2 -> Pin A4 (analogico)
//    - Sensor de luz TSL2561             -> I2C (SDA=A4, SCL=A5)
//    - Modulo rele 5V (active-low)       -> Pin D8 (digital)
//    - Bomba de agua                     -> Via rele
//
// ===========================================================================

#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_TSL2561_U.h>

// ---------------------------------------------------------------------------
//  Pines
// ---------------------------------------------------------------------------
#define SOIL_PIN   A4      // Entrada analogica del sensor de humedad capacitivo
#define RELAY_PIN  8       // Salida digital hacia el modulo rele

// ---------------------------------------------------------------------------
//  Umbrales de humedad (histeresis)
//
//  El sensor capacitivo v1.2 entrega valores analogicos donde un valor MAS
//  BAJO indica suelo MAS HUMEDO.
//
//  - UMBRAL_HUMEDO (370): si la lectura cae por debajo de este valor, el
//    suelo se considera suficientemente humedo -> se apaga la bomba.
//  - UMBRAL_SECO (320):   si la lectura supera este valor, el suelo se
//    considera seco -> se enciende la bomba (si la luz es valida).
//
//  La diferencia entre ambos umbrales crea una banda de histeresis que
//  evita oscilaciones rapidas (encendido/apagado continuo) de la bomba.
// ---------------------------------------------------------------------------
int UMBRAL_HUMEDO = 370;
int UMBRAL_SECO   = 320;

// ---------------------------------------------------------------------------
//  Umbrales de luz (compuerta de seguridad)
//
//  La bomba SOLO se activa si la luz ambiental esta dentro de un rango
//  razonable. Esto previene el riego en condiciones inadecuadas:
//    - Muy poca luz (< LUX_MIN): podria ser de noche o sensor tapado.
//    - Demasiada luz (> LUX_MAX): posible lectura erronea o saturacion.
// ---------------------------------------------------------------------------
float LUX_MIN = 30.0;
float LUX_MAX = 4000.0;

// ---------------------------------------------------------------------------
//  Configuracion del rele
//
//  RELAY_ACTIVE_LOW = true  -> el rele se activa con senal LOW (comun en
//  modulos rele de 5 V con optoacoplador).
// ---------------------------------------------------------------------------
const bool RELAY_ACTIVE_LOW = true;
const int PUMP_ON  = RELAY_ACTIVE_LOW ? LOW  : HIGH;
const int PUMP_OFF = RELAY_ACTIVE_LOW ? HIGH : LOW;

// ---------------------------------------------------------------------------
//  Estado de la bomba
// ---------------------------------------------------------------------------
bool bombaEncendida = false;

// ---------------------------------------------------------------------------
//  Instancia del sensor de luz TSL2561 (direccion flotante, ID 12345)
// ---------------------------------------------------------------------------
Adafruit_TSL2561_Unified tsl = Adafruit_TSL2561_Unified(TSL2561_ADDR_FLOAT, 12345);

// ===========================================================================
//  Funciones auxiliares
// ===========================================================================

/**
 * leerSueloFiltrado() - Lectura filtrada del sensor de humedad.
 *
 * Toma 'n' muestras del pin analogico y devuelve el promedio para reducir
 * el ruido electrico.
 *
 * @param  n  Numero de muestras (por defecto 8).
 * @return    Promedio entero de las 'n' lecturas.
 */
int leerSueloFiltrado(uint8_t n = 8) {
  long acc = 0;
  for (uint8_t i = 0; i < n; i++) {
    acc += analogRead(SOIL_PIN);
    delay(3);
  }
  return (int)(acc / n);
}

/**
 * leerLux() - Lectura filtrada del sensor de luz TSL2561.
 *
 * Toma 'n' lecturas del sensor de luz y devuelve el promedio de las
 * lecturas validas. Descarta valores NaN o negativos.
 *
 * @param  luxOut  Referencia donde se almacena el promedio de lux.
 * @param  n       Numero de muestras (por defecto 3).
 * @return         true si al menos una lectura fue valida, false si no.
 */
bool leerLux(float &luxOut, uint8_t n = 3) {
  sensors_event_t event;
  double sum = 0;
  uint8_t ok = 0;
  for (uint8_t i = 0; i < n; i++) {
    tsl.getEvent(&event);
    if (!isnan(event.light) && event.light >= 0.0f) {
      sum += event.light;
      ok++;
    }
    delay(5);
  }
  if (ok == 0) return false;
  luxOut = (float)(sum / ok);
  return true;
}

// ===========================================================================
//  setup() - Inicializacion del sistema
// ===========================================================================
void setup() {
  // --- Comunicacion serial ---
  Serial.begin(9600);
  delay(1200);

  // --- Configuracion del rele: apagado por defecto ---
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, PUMP_OFF);
  bombaEncendida = false;

  // --- Inicializacion del bus I2C y sensor TSL2561 ---
  Wire.begin();
  if (!tsl.begin()) {
    Serial.println(F("TSL2561 NO detectado. Por seguridad: bomba OFF."));
  } else {
    tsl.enableAutoRange(true);
    tsl.setIntegrationTime(TSL2561_INTEGRATIONTIME_402MS);
  }

  // --- Mensaje de inicio ---
  Serial.println(F("=== YAKU - CONTROLADOR DE RIEGO INTELIGENTE ==="));
  Serial.print(F("  Rele activo en bajo: "));
  Serial.println(RELAY_ACTIVE_LOW ? F("SI") : F("NO"));
  Serial.print(F("  PUMP_ON  = "));
  Serial.println(PUMP_ON == LOW ? F("LOW") : F("HIGH"));
  Serial.print(F("  PUMP_OFF = "));
  Serial.println(PUMP_OFF == LOW ? F("LOW") : F("HIGH"));
  Serial.print(F("  Umbral humedo: "));
  Serial.println(UMBRAL_HUMEDO);
  Serial.print(F("  Umbral seco:   "));
  Serial.println(UMBRAL_SECO);
  Serial.print(F("  Lux min: "));
  Serial.println(LUX_MIN);
  Serial.print(F("  Lux max: "));
  Serial.println(LUX_MAX);

  // --- Autoprueba del rele: encender 600 ms y apagar ---
  Serial.println(F("Autoprueba rele: ON 600 ms -> OFF"));
  digitalWrite(RELAY_PIN, PUMP_ON);
  delay(600);
  digitalWrite(RELAY_PIN, PUMP_OFF);
  delay(600);

  Serial.println(F("Sistema listo. Iniciando ciclo de monitoreo...\n"));
}

// ===========================================================================
//  loop() - Ciclo principal de monitoreo y control
// ===========================================================================
void loop() {
  // --- 1. Lectura de humedad del suelo ---
  int valorSuelo = leerSueloFiltrado(8);

  // Evaluacion con histeresis:
  //   sueloHumedo = true cuando el valor cae POR DEBAJO del umbral humedo
  //   sueloSeco   = true cuando el valor sube POR ENCIMA del umbral seco
  //   Entre ambos umbrales, ninguno es true -> se mantiene el estado actual
  bool sueloHumedo = (valorSuelo < UMBRAL_HUMEDO);
  bool sueloSeco   = (valorSuelo > UMBRAL_SECO);

  // --- 2. Lectura de luz ambiental ---
  float lux = NAN;
  bool luzOK = false;
  bool luzValida = false;

  if (leerLux(lux)) {
    luzOK = true;
    // La luz es valida solo si esta dentro del rango aceptable
    luzValida = (lux >= LUX_MIN && lux <= LUX_MAX);
  } else {
    // Si el sensor falla, forzamos seguridad: NO regar
    luzOK = false;
    luzValida = false;
  }

  // --- 3. Registro en monitor serial ---
  Serial.print(F("Suelo: "));
  Serial.print(valorSuelo);
  Serial.print(F(" | Estado: "));
  if (sueloSeco)        Serial.print(F("SECO"));
  else if (sueloHumedo) Serial.print(F("HUMEDO"));
  else                  Serial.print(F("INTERMEDIO"));

  Serial.print(F(" | Lux: "));
  if (luzOK) {
    Serial.print(lux, 1);
    Serial.print(luzValida ? F(" (VALIDO)") : F(" (FUERA DE RANGO)"));
  } else {
    Serial.print(F("ERROR"));
  }

  Serial.print(F(" | Bomba: "));
  Serial.println(bombaEncendida ? F("ON") : F("OFF"));

  // --- 4. Logica de control de la bomba ---

  // APAGAR la bomba si:
  //   - Ya esta encendida, Y
  //   - El suelo esta humedo (alcanzo el umbral inferior), O
  //   - La luz no es valida (fuera de rango o sensor fallido)
  if (bombaEncendida && (sueloHumedo || !luzValida)) {
    digitalWrite(RELAY_PIN, PUMP_OFF);
    bombaEncendida = false;
    Serial.println(F("  >> Bomba APAGADA (humedad suficiente o luz fuera de rango)"));
  }

  // ENCENDER la bomba si:
  //   - No esta encendida, Y
  //   - El suelo esta seco (supero el umbral superior), Y
  //   - La luz es valida (condiciones adecuadas para riego)
  if (!bombaEncendida && sueloSeco && luzValida) {
    digitalWrite(RELAY_PIN, PUMP_ON);
    bombaEncendida = true;
    Serial.println(F("  >> Bomba ENCENDIDA (suelo seco y luz valida)"));
  }

  // Estado del pin del rele (debug)
  Serial.print(F("  Rele PIN = "));
  Serial.println(digitalRead(RELAY_PIN) == HIGH ? F("HIGH") : F("LOW"));
  Serial.println(F("---------------------------------------"));

  // --- 5. Espera entre ciclos ---
  delay(1200);
}
