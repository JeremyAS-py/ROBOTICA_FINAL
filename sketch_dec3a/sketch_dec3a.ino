// ==========================================================
//  HUMEDAD (Capacitivo v1.2) + BOMBA por RELÉ + LUZ TSL2561
//  - Relé activo-LOW/activo-HIGH configurable
//  - Histeresis de humedad + gating por luz (muy oscuro o muy brillante = APAGAR)
// ==========================================================

#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_TSL2561_U.h>

// -------------------- PINES -------------------------------
#define SOIL_PIN   A4
#define RELAY_PIN  8

// -------------------- UMBRALES HUMEDAD --------------------
// Más húmedo -> número más BAJO
int UMBRAL_HUMEDO = 370; // < 340 => HÚMEDO  -> APAGAR
int UMBRAL_SECO   = 320; // > 400 => SECO    -> ENCENDER
// Zona 340..400 = INTERMEDIO

// -------------------- UMBRALES LUZ (lux) ------------------
// Luz “válida” para regar: entre LUX_MIN y LUX_MAX
// Demasiado oscuro (<LUX_MIN) o demasiado brillante (>LUX_MAX) => APAGAR
float LUX_MIN = 30.0;      // oscuro si < 30 lux
float LUX_MAX = 4000.0;   // muy brillante si > 15k lux (ajusta a exterior/interior)

// ------------- CONFIG DEL RELÉ ----------------------------
// true  = relé ACTIVO-LOW (lo más común)
// false = relé ACTIVO-HIGH
const bool RELAY_ACTIVE_LOW = true;
const int PUMP_ON  = RELAY_ACTIVE_LOW ? LOW  : HIGH;  // ENCIENDE
const int PUMP_OFF = RELAY_ACTIVE_LOW ? HIGH : LOW;   // APAGA

bool bombaEncendida = false;

// -------------------- TSL2561 -----------------------------
Adafruit_TSL2561_Unified tsl = Adafruit_TSL2561_Unified(TSL2561_ADDR_FLOAT, 12345);

// ---------- UTIL: leer humedad filtrada -------------------
int leerSueloFiltrado(uint8_t n = 8) {
  long acc = 0;
  for (uint8_t i = 0; i < n; i++) {
    acc += analogRead(SOIL_PIN);
    delay(3);
  }
  return (int)(acc / n);
}

// ---------- UTIL: leer lux con manejo de error ------------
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

// ==========================================================
//                          SETUP
// ==========================================================
void setup() {
  Serial.begin(9600);
  delay(1200);

  // Relé
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, PUMP_OFF);
  bombaEncendida = false;

  // I2C + TSL2561
  Wire.begin();
  if (!tsl.begin()) {
    Serial.println(F("TSL2561 NO detectado. Por seguridad: bomba OFF."));
  } else {
    // Auto-gain y tiempo de integración largo para más rango
    tsl.enableAutoRange(true);
    tsl.setIntegrationTime(TSL2561_INTEGRATIONTIME_402MS);
  }

  Serial.println(F("=== HUMEDAD + LUZ (TSL2561) + BOMBA ==="));
  Serial.print(F("Relé activo-LOW: ")); Serial.println(RELAY_ACTIVE_LOW ? F("SI") : F("NO"));
  Serial.print(F("PUMP_ON="));  Serial.println(PUMP_ON == HIGH ? F("HIGH") : F("LOW"));
  Serial.print(F("PUMP_OFF=")); Serial.println(PUMP_OFF == HIGH ? F("HIGH") : F("LOW"));
  Serial.print(F("Lux válidos para regar: [")); Serial.print(LUX_MIN); Serial.print(F(", ")); Serial.print(LUX_MAX); Serial.println(F("]"));

  // Autoprueba relé
  Serial.println(F("Autoprueba relé: ON 600ms -> OFF"));
  digitalWrite(RELAY_PIN, PUMP_ON);
  delay(600);
  digitalWrite(RELAY_PIN, PUMP_OFF);
  delay(600);
}

// ==========================================================
//                           LOOP
// ==========================================================
void loop() {
  // --- HUMEDAD ---
  int valorSuelo = leerSueloFiltrado(8);
  bool sueloHumedo = (valorSuelo < UMBRAL_HUMEDO);
  bool sueloSeco   = (valorSuelo > UMBRAL_SECO);

  // --- LUZ ---
  float lux = NAN;
  bool luzOK = false;
  bool luzValida = false;
  if (leerLux(lux)) {
    luzOK = true;
    luzValida = (lux >= LUX_MIN && lux <= LUX_MAX);
  } else {
    // Si falla la lectura de luz, forzamos seguridad: NO regar
    luzOK = false;
    luzValida = false;
  }

  // ---- LOG SERIAL ----
  Serial.print(F("Humedad crudo: ")); Serial.print(valorSuelo);
  Serial.print(F(" | "));
  if (sueloSeco)      Serial.print(F("SECO"));
  else if (sueloHumedo) Serial.print(F("HUMEDO"));
  else                Serial.print(F("INTERMEDIO"));

  Serial.print(F(" || Lux: "));
  if (luzOK) {
    Serial.print(lux, 1);
    Serial.print(F(" ("));
    Serial.print(luzValida ? F("VAL.") : F("FUERA"));
    Serial.print(F(")"));
  } else {
    Serial.print(F("N/A"));
  }

  Serial.print(F(" || Bomba: "));
  Serial.println(bombaEncendida ? F("ON") : F("OFF"));

  // ---- LÓGICA DE CONTROL ----
  // 1) Causas de APAGADO (tienen prioridad):
  //    - Suelo HÚMEDO
  //    - Luz fuera de rango (muy oscuro o muy brillante)
  if (bombaEncendida && (sueloHumedo || !luzValida)) {
    digitalWrite(RELAY_PIN, PUMP_OFF);
    bombaEncendida = false;
    Serial.println(F("💧 APAGANDO BOMBA (humedad suficiente o luz fuera de rango)"));
  }

  // 2) Encendido solo si: suelo SECO Y luz dentro del rango válido
  if (!bombaEncendida && sueloSeco && luzValida) {
    digitalWrite(RELAY_PIN, PUMP_ON);
    bombaEncendida = true;
    Serial.println(F("🔥 ENCENDIENDO BOMBA (suelo seco y luz válida)"));
  }

  // Estado del pin del relé
  Serial.print(F("Relé PIN = "));
  Serial.println(digitalRead(RELAY_PIN) == HIGH ? F("HIGH") : F("LOW"));
  Serial.println(F("---------------------------------------"));

  delay(1200);
}
