#include <SPI.h>

// Shows a still 8x8 heart on the Peltier grid.
// Heart cells are held hot, the rest cold. "Hot" and "cold" refer to the
// display side; if a module is reversed, swap its two wires.
//
// Wiring: D11 -> D-In, D13 -> CLK, D10 -> Latch, D5 -> nSleep

// ============================================================================
// CONSTANTS
// ============================================================================

// Pins (Uno / Nano)
const uint8_t LATCH_PIN     = 10;   // must stay D10 (PB2): see LATCH_LOW/HIGH
const uint8_t OE_PIN        = 9;    // 74HC595 /OE, optional
const uint8_t DRIVER_EN_PIN = 5;    // driver nSleep
#define LATCH_LOW()  (PORTB &= ~(1 << PB2))
#define LATCH_HIGH() (PORTB |=  (1 << PB2))

const uint32_t SERIAL_BAUD = 115200;

// Grid
const uint8_t GRID_W        = 8;
const uint8_t GRID_H        = 8;
const uint8_t NUM_PELTIERS  = 64;                // must be a multiple of 4
const uint8_t NUM_REGISTERS = NUM_PELTIERS / 4;  // 4 Peltiers per 74HC595

// Power, 0..63 (63 = 100%)
const uint8_t  HOT_DUTY      = 63;
const uint8_t  COLD_DUTY     = 12;      // ~19%
const uint8_t  BOOT_HOT_DUTY = 63;
const uint16_t BOOT_HOT_MS   = 15000;   // all Peltiers hot before the image

// SPI clock. If the far end of the chain misbehaves, lower it.
const uint32_t SPI_HZ = 4000000;

// PWM frequency: 1 = ~496 Hz, 0 = ~248 Hz
#define BAM_FAST 0

// Shifting out one frame must fit in the shortest BAM slot.
const uint32_t SHIFT_US = NUM_REGISTERS * (8000000UL / SPI_HZ + 1);
const uint32_t SLOT_US  = BAM_FAST ? 32 : 64;

// Bit-angle modulation (BAM)
const uint8_t BAM_BITS = 6;
const uint8_t MAX_DUTY = (1 << BAM_BITS) - 1;    // 63 = 100%
const uint8_t SLOT_OCR[BAM_BITS] = { 7, 15, 31, 63, 127, 255 };  // Timer2 compare per bit-plane

// Output bits per Peltier. 11 is never used.
const uint8_t OUT_OFF  = 0b00;
const uint8_t OUT_HOT  = 0b10;   // QB/QD/QF/QH high
const uint8_t OUT_COLD = 0b01;   // QA/QC/QE/QG high

// Logical id (row-major, 0 = top left) -> position on the shift-register chain.
// Positions 0-3 are on the chip farthest from the Arduino.
const uint8_t PELTIER_MAP[] = {
  56, 57, 58, 59, 60, 61, 62, 63,   // y=0
  48, 49, 50, 51, 52, 53, 54, 55,   // y=1
  40, 41, 42, 43, 44, 45, 46, 47,   // y=2
  32, 33, 34, 35, 36, 37, 38, 39,   // y=3
  24, 25, 26, 27, 28, 29, 30, 31,   // y=4
  16, 17, 18, 19, 20, 21, 22, 23,   // y=5
   8,  9, 10, 11, 12, 13, 14, 15,   // y=6
   0,  1,  2,  3,  4,  5,  6,  7,   // y=7
};

// Image
const uint8_t HOT  = 50;   // any value > 0 is hot
const uint8_t COLD = 0;

#define H HOT
#define _ COLD
const uint8_t IMAGE[GRID_H][GRID_W] PROGMEM = {
  { _, H, H, _, _, H, H, _ },
  { H, H, H, H, H, H, H, H },
  { H, H, H, H, H, H, H, H },
  { H, H, H, H, H, H, H, H },
  { _, H, H, H, H, H, H, _ },
  { _, _, H, H, H, H, _, _ },
  { _, _, _, H, H, _, _, _ },
  { _, _, _, _, _, _, _, _ },
};
#undef H
#undef _

static_assert(GRID_W * GRID_H == NUM_PELTIERS, "grid must have NUM_PELTIERS cells");
static_assert(sizeof(PELTIER_MAP) == NUM_PELTIERS, "PELTIER_MAP needs NUM_PELTIERS entries");
static_assert(SHIFT_US < SLOT_US, "SPI too slow for this many registers: raise SPI_HZ or use BAM_FAST 0");

// Bit b of every output's duty, per register. Plane b is shown for 2^b time units.
volatile uint8_t bitPlanes[BAM_BITS][NUM_REGISTERS];

// Shows the next bit-plane and sets how long it stays on.
ISR(TIMER2_COMPA_vect) {
  static uint8_t plane = 0;

  OCR2A = SLOT_OCR[plane];   // not double-buffered: set it first

  const uint8_t* p = (const uint8_t*)bitPlanes[plane];
  SPDR = p[0];
  for (uint8_t r = 1; r < NUM_REGISTERS; r++) {
    uint8_t next = p[r];
    while (!(SPSR & (1 << SPIF)));
    SPDR = next;
  }
  while (!(SPSR & (1 << SPIF)));

  LATCH_HIGH();
  LATCH_LOW();

  if (++plane >= BAM_BITS) plane = 0;
}

// ============================================================================
// HARDWARE
// ============================================================================

// True if every physical Peltier appears exactly once in PELTIER_MAP.
static bool peltierMapValid() {
  for (uint8_t i = 0; i < NUM_PELTIERS; i++) {
    if (PELTIER_MAP[i] >= NUM_PELTIERS) return false;
    for (uint8_t j = i + 1; j < NUM_PELTIERS; j++)
      if (PELTIER_MAP[i] == PELTIER_MAP[j]) return false;
  }
  return true;
}

static void shiftFrameBlocking(uint8_t value) {
  for (uint8_t r = 0; r < NUM_REGISTERS; r++) {
    SPDR = value;
    while (!(SPSR & (1 << SPIF)));
  }
  LATCH_HIGH();
  LATCH_LOW();
}

void setupHardware() {
  // Drivers and 595 outputs off. Level is set before OUTPUT to avoid a glitch.
  digitalWrite(DRIVER_EN_PIN, LOW);
  pinMode(DRIVER_EN_PIN, OUTPUT);
  digitalWrite(OE_PIN, HIGH);
  pinMode(OE_PIN, OUTPUT);

  pinMode(LATCH_PIN, OUTPUT);
  SPI.begin();
  SPI.beginTransaction(SPISettings(SPI_HZ, MSBFIRST, SPI_MODE0));
  LATCH_LOW();

  // Clear all outputs.
  for (uint8_t b = 0; b < BAM_BITS; b++)
    for (uint8_t r = 0; r < NUM_REGISTERS; r++)
      bitPlanes[b][r] = 0;
  shiftFrameBlocking(0x00);

  cli();
  TCCR2A = (1 << WGM21);   // CTC
#if BAM_FAST
  TCCR2B = (1 << CS22);                  // /64
#else
  TCCR2B = (1 << CS22) | (1 << CS20);    // /128
#endif
  TCNT2  = 0;
  OCR2A  = SLOT_OCR[0];
  TIFR2  = (1 << OCF2A);
  TIMSK2 = (1 << OCIE2A);
  sei();

  digitalWrite(OE_PIN, LOW);

  // Drivers stay off if the map is bad.
  if (peltierMapValid()) digitalWrite(DRIVER_EN_PIN, HIGH);
}

// Sets one Peltier (logical id) to OUT_OFF / OUT_HOT / OUT_COLD at duty 0..63.
static void writePeltier(uint8_t id, uint8_t outBits, uint8_t duty) {
  id = PELTIER_MAP[id];
  if (duty > MAX_DUTY) duty = MAX_DUTY;
  if (duty == 0) outBits = OUT_OFF;

  uint8_t reg   = id >> 2;
  uint8_t shift = (id & 3) << 1;
  uint8_t clear = ~(uint8_t)(0b11 << shift);
  uint8_t set   = (uint8_t)((outBits & 0b11) << shift);

  uint8_t bit = 1;
  for (uint8_t b = 0; b < BAM_BITS; b++, bit <<= 1) {
    uint8_t v = bitPlanes[b][reg] & clear;
    if (duty & bit) v |= set;
    bitPlanes[b][reg] = v;
  }
}

// ============================================================================
// PELTIERS
// ============================================================================

// value > 0 = hot, 0 = cold. Held until set again.
void setPeltier(uint8_t id, uint8_t value) {
  if (id >= NUM_PELTIERS) return;
  if (value > 0) writePeltier(id, OUT_HOT, HOT_DUTY);
  else           writePeltier(id, OUT_COLD, COLD_DUTY);
}

// No current. Not used by the image.
void offPeltier(uint8_t id) {
  if (id >= NUM_PELTIERS) return;
  writePeltier(id, OUT_OFF, 0);
}

// ============================================================================
// IMAGE
// ============================================================================

static inline uint8_t gridToId(uint8_t x, uint8_t y) {
  return y * GRID_W + x;
}

void showImage() {
  for (uint8_t y = 0; y < GRID_H; y++)
    for (uint8_t x = 0; x < GRID_W; x++)
      setPeltier(gridToId(x, y), pgm_read_byte(&IMAGE[y][x]));
}

void printImage() {
  Serial.println(F("[Heart]"));
  for (uint8_t y = 0; y < GRID_H; y++) {
    Serial.print(F("  y="));
    Serial.print(y);
    Serial.print(' ');
    for (uint8_t x = 0; x < GRID_W; x++) {
      Serial.print(' ');
      Serial.print(pgm_read_byte(&IMAGE[y][x]) ? 'H' : '.');
    }
    Serial.println();
  }
}

// ============================================================================
// MAIN
// ============================================================================
void setup() {
  Serial.begin(SERIAL_BAUD);
  setupHardware();
  Serial.println(F("Boot: all Peltiers hot (01)"));

  for (uint8_t i = 0; i < NUM_PELTIERS; i++)
    writePeltier(i, OUT_HOT, BOOT_HOT_DUTY);
  delay(BOOT_HOT_MS);

  showImage();
  printImage();
}

void loop() {
  // The timer interrupt keeps the image on.
}
