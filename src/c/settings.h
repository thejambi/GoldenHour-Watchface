#pragma once
#include <pebble.h>

enum { SEC_EVERY, SEC_FIVE, SEC_SHAKE, SEC_OFF, SEC_COUNT };
enum { TH_BLUEPRINT, TH_MIDNIGHT, TH_OXBLOOD, TH_PAPER, TH_GOLDEN, TH_COUNT };

// Persisted whole. APPEND-ONLY, so older, shorter saves keep their choices.
#define SETTINGS_VERSION 1
typedef struct {
  uint8_t version;
  uint8_t seconds;
  uint8_t theme;
  bool show_date;
  bool light_ground;   // black-and-white watches: black ink on white
} Settings;

extern Settings g_cfg;
void settings_init(void (*changed)(void));
