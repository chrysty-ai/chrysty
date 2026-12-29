// What the ready-made program measures with: every sensor that it knows by its name. Those on wires of their own language
// are read with their makers' libraries, the others from the volts on a pin.
//
// cloud/brain/wires.ts has the same names (READS), with the same values in the same order, and calculates the same from
// volts (saysOf): what the table on the screen says, a real board says too. cloud/test/ready-made.test.ts holds them together.
#pragma once
#include <Arduino.h>
#include <Wire.h>

#include <AS5600.h>
#include <Adafruit_ADXL345_U.h>
#include <Adafruit_AMG88xx.h>
#include <Adafruit_BME280.h>
#include <Adafruit_BME680.h>
#include <Adafruit_INA219.h>
#include <Adafruit_LIS3DH.h>
#include <Adafruit_LTR390.h>
#include <Adafruit_MCP9808.h>
#include <Adafruit_MLX90614.h>
#include <Adafruit_MPR121.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_SHT31.h>
#include <Adafruit_SHT4x.h>
#include <Adafruit_TSL2591.h>
#include <Adafruit_VEML7700.h>
#include <Adafruit_VL53L0X.h>
#include <Adafruit_VL53L1X.h>
#include <Adafruit_VL6180X.h>
#include <Adafruit_seesaw.h>
#include <BH1750.h>
#include <DHT.h>
#include <DallasTemperature.h>
#include <HX711.h>
#include <OneWire.h>
#include <SensirionI2cScd4x.h>
#include <vl53l4cd_class.h>

#include <algorithm>
#include <functional>
#include <mutex>
#include <vector>

// --- From the volts on a pin ---

inline bool on_volts(const String& kind) {
  for (const char* one : {"analog", "loudness", "thermistor", "photoresistor", "tmp36", "acs712", "gp2y0a21"})
    if (kind == one) return true;
  return false;
}
// `from` and `to`: what the part gives at its least and at its most, in percent of 3.3 volts.
inline double volts_say(const String& kind, double volts, double from, double to, bool flip = false) {
  const double ohms = std::max(1.0, 10000 * (3.3 / std::max(0.001, volts) - 1));  // of a part that hangs on 3.3 volts, with 10 kΩ to ground
  const double share = (volts / 0.033 - from) / (to - from == 0 ? 1 : to - from);
  if (kind == "thermistor") return round((1 / (1 / 298.15 + log(ohms / 10000) / 3950) - 273.15) * 10) / 10;
  if (kind == "photoresistor") return round(10 * pow(12600 / ohms, 1 / 0.7));
  if (kind == "tmp36") return round((volts - 0.5) * 1000) / 10;
  if (kind == "acs712") return round((10 * share - 5) * 10) / 10;
  if (kind == "gp2y0a21") return round(33.9 / std::max(0.1, volts) - 4.74);
  const double percent = constrain(round(share * 100), 0.0, 100.0);
  return flip && kind == "analog" ? 100 - percent : percent;
}
inline double pin_says(const String& kind, int pin, double from, double to, bool flip) {
  if (kind == "acs712" && from == 0 && to == 100) from = 21.4, to = 46.6;  // behind the two resistors that a board of 3.3 volts needs
  if (kind == "loudness") {  // a microphone swings around its middle: how far, for a twentieth of a second
    uint32_t low = 5000, high = 0;
    for (const unsigned long begun = millis(); millis() - begun < 50;) {
      const uint32_t now = analogReadMilliVolts(pin);
      low = std::min(low, now), high = std::max(high, now);
    }
    return volts_say(kind, from * 0.033 + (high - low) / 2000.0, from, to);
  }
  uint32_t all = 0;  // one look alone trembles
  for (int i = 0; i < 16; i++) all += analogReadMilliVolts(pin);
  return volts_say(kind, all / 16000.0, from, to, flip);
}

// --- With a language of its own ---

// Parts on two wires share them, and the board has two ports for that. A screen that hangs there writes past Wire: so
// whoever wants the wires holds this first.
inline std::recursive_mutex on_wires;
inline TwoWire* port(int sda, int scl, int most = 2) {
  static struct { int sda, scl; } taken[2] = {{-1, -1}, {-1, -1}};
  for (int i = 0; i < most; i++) {
    TwoWire* wires = i ? &Wire1 : &Wire;
    if (taken[i].sda < 0) {
      if (!wires->begin(sda, scl, 100000)) return nullptr;
      wires->setTimeOut(50);
      taken[i] = {sda, scl};
    }
    if (taken[i].sda == sda && taken[i].scl == scl) return wires;
  }
  return nullptr;
}

struct Sensor {
  String kind, why;                      // why it says nothing
  int pins[2], address, full;            // `full`: grams on a scale that carries all it can
  double steps = 10;                     // so finely it is told: in tenths
  TwoWire* wires = nullptr;
  std::function<bool()> begins;          // false: it isn't there
  std::function<bool(double*)> looks;    // its values, in their order. False: nothing new
  double values[4] = {NAN, NAN, NAN, NAN};
  bool there = false, told = false;      // `told`: somebody has heard why
  bool never = false;                    // it can't be read on these pins at all
  unsigned long tried = 0, looked = 0;

  bool answers() {
    if (!address) return true;
    wires->beginTransmission(address);
    return wires->endTransmission() == 0;
  }
  void lost(const String& words) {
    if (why != words) why = words, told = false;
    there = false;
    std::fill(values, values + 4, NAN);
  }
  // One of its values; NAN while it has none. Several that are asked for together come from one look.
  double says(int which) {
    if (never) return NAN;
    std::unique_lock<std::recursive_mutex> one(on_wires, std::defer_lock);
    if (address) one.lock();
    const unsigned long now = millis();
    if (!there && (!tried || now - tried > 5000)) {
      tried = std::max(1UL, now), looked = 0;
      there = answers() && begins();
      if (there) why = "", told = false;
      else lost(address ? "nothing answers at 0x" + String(address, HEX) + " on the pins " + String(pins[0]) + " and " + String(pins[1]) + ". Look at its wires" : "it doesn't answer on pin " + String(pins[0]) + ". Look at its wires");
    }
    if (there && (!looked || now - looked > 300)) {
      looked = std::max(1UL, now);
      if (!answers()) lost("it has gone silent. Look at its wires");
      else looks(values);
    }
    return there && which >= 0 && which < 4 && !isnan(values[which]) ? round(values[which] * steps) / steps : NAN;
  }
};
// How far something leans, from what the earth pulls on each of its sides.
inline bool leans(double* says, double x, double y, double z) {
  const double all = sqrt(x * x + y * y + z * z);
  if (all < 0.01) return says[0] = says[1] = NAN, false;
  says[0] = asin(constrain(x / all, -1.0, 1.0)) * RAD_TO_DEG, says[1] = asin(constrain(y / all, -1.0, 1.0)) * RAD_TO_DEG;
  return true;
}

// The one of this kind on these pins, the same for all its values; null: the program doesn't know it. What it begins stays
// as long as the program.
inline Sensor* sensor_on(const String& kind, const int* pins, int address, int full = 0, int ports = 2) {
  static std::vector<Sensor*> all;
  // Where one is by itself, when nobody said it.
  static const struct { const char* kind; uint8_t at; } HOMES[] = {
      {"bme280", 0x77}, {"bme680", 0x77}, {"sht31", 0x44}, {"sht40", 0x44}, {"scd40", 0x62}, {"mcp9808", 0x18}, {"mlx90614", 0x5A}, {"amg8833", 0x69}, {"bh1750", 0x23},
      {"veml7700", 0x10}, {"tsl2591", 0x29}, {"ltr390", 0x53}, {"mpu6050", 0x68}, {"lis3dh", 0x18}, {"adxl345", 0x53}, {"as5600", 0x36}, {"vl53l0x", 0x29}, {"vl53l1x", 0x29},
      {"vl53l4cd", 0x29}, {"vl6180x", 0x29}, {"stemmasoil", 0x36}, {"ina219", 0x40}, {"mpr121", 0x5A}};
  int home = 0;
  for (const auto& one : HOMES)
    if (kind == one.kind) home = one.at;
  if (!home && kind != "dht11" && kind != "dht22" && kind != "ds18b20" && kind != "hx711") return nullptr;
  const int at = !home ? 0 : address ? address : home;
  for (Sensor* one : all)
    if (one->kind == kind && one->pins[0] == pins[0] && (home ? one->pins[1] == pins[1] && one->address == at : true)) return one;

  Sensor* made = new Sensor;
  all.push_back(made);
  made->kind = kind, made->pins[0] = pins[0], made->pins[1] = pins[1], made->address = at, made->full = full > 0 ? full : 5000;
  if (home) {
    TwoWire* wires = made->wires = port(pins[0], pins[1], ports);
    if (!wires || (kind == "adxl345" && wires != &Wire)) {  // its library knows only the first port
      made->never = true;
      made->why = "it has to hang on the same two pins as the other parts on two wires";
      return made;
    }
  }
  TwoWire* const wires = made->wires;
  const int one = pins[0], two = pins[1];

  // Warmth, damp, air.
  if (kind == "dht11" || kind == "dht22") {
    auto* its = new DHT(one, kind == "dht11" ? DHT11 : DHT22);
    made->begins = [=] { return its->begin(), !isnan(its->readTemperature()); };
    made->looks = [=](double* says) { return says[0] = its->readTemperature(), says[1] = its->readHumidity(), true; };
  } else if (kind == "ds18b20") {
    auto* its = new DallasTemperature(new OneWire(one));
    auto* asked = new unsigned long(0);  // it calculates for most of a second: meanwhile others are read
    made->begins = [=] { return its->begin(), its->setWaitForConversion(false), *asked = 0, its->getDeviceCount() > 0; };
    made->looks = [=](double* says) {
      if (*asked && millis() - *asked < 800) return false;
      if (*asked) {
        const float now = its->getTempCByIndex(0);
        says[0] = now < -100 ? NAN : now;
      }
      its->requestTemperatures(), *asked = std::max(1UL, millis());
      return true;
    };
  } else if (kind == "bme280") {
    auto* its = new Adafruit_BME280;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) { return says[0] = its->readTemperature(), says[1] = its->readHumidity(), says[2] = its->readPressure() / 100, true; };
  } else if (kind == "bme680") {
    auto* its = new Adafruit_BME680(wires);
    auto* asked = new bool(false);  // it warms its gas sensor first: what it found is fetched at the next look
    made->begins = [=] { return *asked = false, its->begin(at) && its->setTemperatureOversampling(BME680_OS_8X) && its->setHumidityOversampling(BME680_OS_2X) && its->setPressureOversampling(BME680_OS_4X) && its->setGasHeater(320, 150); };
    made->looks = [=](double* says) {
      if (*asked && its->endReading()) says[0] = its->temperature, says[1] = its->humidity, says[2] = its->pressure / 100.0, says[3] = its->gas_resistance / 1000.0;
      return *asked = its->beginReading() != 0;
    };
  } else if (kind == "sht31") {
    auto* its = new Adafruit_SHT31(wires);
    made->begins = [=] { return its->begin(at); };
    made->looks = [=](double* says) {
      float warm = NAN, damp = NAN;
      its->readBoth(&warm, &damp);
      return says[0] = warm, says[1] = damp, true;
    };
  } else if (kind == "sht40") {
    auto* its = new Adafruit_SHT4x;
    made->begins = [=] { return its->begin(wires); };
    made->looks = [=](double* says) {
      sensors_event_t damp, warm;
      const bool did = its->getEvent(&damp, &warm);
      return says[0] = did ? warm.temperature : NAN, says[1] = did ? damp.relative_humidity : NAN, true;
    };
  } else if (kind == "scd40") {  // a new value every five seconds
    auto* its = new SensirionI2cScd4x;
    made->begins = [=] { return its->begin(*wires, at), its->stopPeriodicMeasurement(), delay(500), its->startPeriodicMeasurement() == 0; };
    made->looks = [=](double* says) {
      bool ready = false;
      uint16_t air = 0;
      float warm = NAN, damp = NAN;
      if (its->getDataReadyStatus(ready) || !ready || its->readMeasurement(air, warm, damp) || !air) return false;
      return says[0] = air, says[1] = warm, says[2] = damp, true;
    };
  } else if (kind == "mcp9808") {
    auto* its = new Adafruit_MCP9808;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) { return says[0] = its->readTempC(), true; };
  } else if (kind == "mlx90614") {
    auto* its = new Adafruit_MLX90614;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) { return says[0] = its->readObjectTempC(), says[1] = its->readAmbientTempC(), true; };
  } else if (kind == "amg8833") {
    auto* its = new Adafruit_AMG88xx;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) {
      float dots[AMG88xx_PIXEL_ARRAY_SIZE];
      its->readPixels(dots);
      return says[0] = *std::max_element(dots, dots + AMG88xx_PIXEL_ARRAY_SIZE), true;
    };
  // Light.
  } else if (kind == "bh1750") {
    auto* its = new BH1750(at);
    made->begins = [=] { return its->begin(BH1750::CONTINUOUS_HIGH_RES_MODE, at, wires) && (delay(180), true); };
    made->looks = [=](double* says) {
      const float now = its->readLightLevel();
      return says[0] = now < 0 ? NAN : now < 10 ? now : round(now), true;
    };
  } else if (kind == "veml7700") {
    auto* its = new Adafruit_VEML7700;
    made->begins = [=] { return its->begin(wires) && (its->setGain(VEML7700_GAIN_1_8), its->setIntegrationTime(VEML7700_IT_100MS), true); };
    made->looks = [=](double* says) {
      const float now = its->readLux(VEML_LUX_CORRECTED);
      return says[0] = now < 10 ? now : round(now), true;
    };
  } else if (kind == "tsl2591") {
    auto* its = new Adafruit_TSL2591(2591);
    auto* sun = new bool(false);  // in bright light it makes less of what it sees
    made->begins = [=] { return *sun = false, its->begin(wires, at) && (its->setGain(TSL2591_GAIN_MED), its->setTiming(TSL2591_INTEGRATIONTIME_100MS), true); };
    made->looks = [=](double* says) {
      const uint32_t both = its->getFullLuminosity();
      const uint16_t full = both & 0xffff, warm = both >> 16;
      if (!*sun && full > 36000) return its->setGain(TSL2591_GAIN_LOW), *sun = true, false;
      const float now = its->calculateLux(full, warm);
      if (*sun && full < 1000) its->setGain(TSL2591_GAIN_MED), *sun = false;
      return says[0] = now < 0 || isnan(now) ? (full ? NAN : 0) : now < 10 ? now : round(now), true;
    };
  } else if (kind == "ltr390") {  // UV light and daylight, one after the other
    auto* its = new Adafruit_LTR390;
    auto* day = new bool(false);
    const auto now = [=] {
      its->setMode(*day ? LTR390_MODE_ALS : LTR390_MODE_UVS), its->setGain(*day ? LTR390_GAIN_1 : LTR390_GAIN_18), its->setResolution(*day ? LTR390_RESOLUTION_18BIT : LTR390_RESOLUTION_20BIT);
    };
    made->begins = [=] { return its->begin(wires) && (*day = false, now(), delay(500), true); };
    made->looks = [=](double* says) {
      if (!its->newDataAvailable()) return false;
      if (*day) says[1] = round(0.6 * its->readALS());
      else says[0] = its->readUVS() / 2300.0;
      return *day = !*day, now(), true;
    };
  // How it stands, and how far something is.
  } else if (kind == "mpu6050") {
    auto* its = new Adafruit_MPU6050;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) {
      sensors_event_t pull, turn, warm;
      return its->getEvent(&pull, &turn, &warm) && leans(says, pull.acceleration.x, pull.acceleration.y, pull.acceleration.z);
    };
  } else if (kind == "lis3dh") {
    auto* its = new Adafruit_LIS3DH(wires);
    made->begins = [=] { return its->begin(at); };
    made->looks = [=](double* says) {
      sensors_event_t pull;
      return its->getEvent(&pull) && leans(says, pull.acceleration.x, pull.acceleration.y, pull.acceleration.z);
    };
  } else if (kind == "adxl345") {
    auto* its = new Adafruit_ADXL345_Unified(345);
    made->begins = [=] { return its->begin(at); };
    made->looks = [=](double* says) {
      sensors_event_t pull;
      return its->getEvent(&pull) && leans(says, pull.acceleration.x, pull.acceleration.y, pull.acceleration.z);
    };
  } else if (kind == "as5600") {
    auto* its = new AS5600(wires);
    made->begins = [=] { return its->begin(); };
    made->looks = [=](double* says) { return says[0] = its->detectMagnet() ? its->readAngle() * 360.0 / 4096 : NAN, true; };
  } else if (kind == "vl53l0x") {
    auto* its = new Adafruit_VL53L0X;
    made->begins = [=] { return its->begin(at, false, wires); };
    made->looks = [=](double* says) {
      VL53L0X_RangingMeasurementData_t far;
      const bool did = its->rangingTest(&far, false) == VL53L0X_ERROR_NONE && far.RangeStatus != 4;
      return says[0] = did ? far.RangeMilliMeter / 10.0 : NAN, true;
    };
  } else if (kind == "vl53l1x") {
    auto* its = new Adafruit_VL53L1X;
    made->begins = [=] { return its->begin(at, wires) && its->startRanging(); };
    made->looks = [=](double* says) {
      if (!its->dataReady()) return false;
      const int now = its->distance();
      return its->clearInterrupt(), says[0] = now < 0 ? NAN : now / 10.0, true;
    };
  } else if (kind == "vl53l4cd") {
    auto* its = new VL53L4CD(wires, -1);
    made->begins = [=] { return its->begin(), its->InitSensor(at << 1) == 0 && its->VL53L4CD_SetRangeTiming(50, 0) == 0 && its->VL53L4CD_StartRanging() == 0; };
    made->looks = [=](double* says) {
      uint8_t ready = 0;
      if (its->VL53L4CD_CheckForDataReady(&ready) || !ready) return false;
      VL53L4CD_Result_t far;
      its->VL53L4CD_ClearInterrupt();
      const bool did = its->VL53L4CD_GetResult(&far) == 0 && far.range_status == 0;
      return says[0] = did ? far.distance_mm / 10.0 : NAN, true;
    };
  } else if (kind == "vl6180x") {
    auto* its = new Adafruit_VL6180X;
    made->begins = [=] { return its->begin(wires); };
    made->looks = [=](double* says) {
      const uint8_t now = its->readRange();
      return says[0] = its->readRangeStatus() == VL6180X_ERROR_NONE ? now / 10.0 : NAN, true;
    };
  // Earth, electricity, weight, touch.
  } else if (kind == "stemmasoil") {
    auto* its = new Adafruit_seesaw(wires);
    made->begins = [=] { return its->begin(at); };
    made->looks = [=](double* says) {
      const uint16_t now = its->touchRead(0);  // about 200 in the air, 1000 in wet earth
      return says[0] = now > 4095 ? NAN : constrain(round((now - 200) / 8.0), 0.0, 100.0), says[1] = its->getTemp(), true;
    };
  } else if (kind == "ina219") {
    auto* its = new Adafruit_INA219(at);
    made->begins = [=] { return its->begin(wires); };
    made->steps = 1000;  // small currents matter
    made->looks = [=](double* says) { return says[0] = its->getCurrent_mA() / 1000, says[1] = its->getBusVoltage_V(), true; };
  } else if (kind == "hx711") {
    auto* its = new HX711;
    auto* empty = new long(0);
    const double steps = 2100000.0 / made->full;  // what a usual cell of 1 mV per volt gives for a gram: a true scale is set with a known weight
    made->begins = [=] {
      its->begin(one, two);
      if (!its->wait_ready_timeout(1000)) return false;
      return *empty = its->read_average(5), true;  // whatever lies on it when it starts counts as nothing
    };
    made->looks = [=](double* says) { return its->is_ready() && (says[0] = round((its->read() - *empty) / steps), true); };
  } else {
    auto* its = new Adafruit_MPR121;
    made->begins = [=] { return its->begin(at, wires); };
    made->looks = [=](double* says) {  // the first pad that is touched, from 1 on. 0: none
      const uint16_t now = its->touched() & 0xfff;
      return says[0] = now ? __builtin_ctz(now) + 1 : 0, true;
    };
  }
  return made;
}
