#include "settings.h"

Settings g_cfg = { .version = SETTINGS_VERSION };
static void (*s_cb)(void);

#define KEY_SETTINGS 20

// Clay sends selects as strings and toggles as ints; accept either.
static int tup_int(DictionaryIterator *it, uint32_t key, int fallback) {
  Tuple *t = dict_find(it, key);
  if (!t) return fallback;
  if (t->type == TUPLE_CSTRING) return atoi(t->value->cstring);
  // Read only the bytes that were sent: a toggle may arrive one byte wide.
  switch (t->length) {
    case 1:  return t->value->uint8;
    case 2:  return t->value->int16;
    default: return (int)t->value->int32;
  }
}

static void clamp(void) {
  if (g_cfg.seconds >= SEC_COUNT) g_cfg.seconds = SEC_EVERY;
  if (g_cfg.theme >= TH_COUNT) g_cfg.theme = TH_BLUEPRINT;
}

static void inbox(DictionaryIterator *it, void *ctx) {
  g_cfg.seconds   = tup_int(it, MESSAGE_KEY_Seconds, g_cfg.seconds);
  g_cfg.theme     = tup_int(it, MESSAGE_KEY_Theme, g_cfg.theme);
  g_cfg.show_date = tup_int(it, MESSAGE_KEY_ShowDate, g_cfg.show_date) != 0;
  g_cfg.light_ground = tup_int(it, MESSAGE_KEY_LightGround, g_cfg.light_ground) != 0;
  clamp();
  persist_write_data(KEY_SETTINGS, &g_cfg, sizeof g_cfg);
  if (s_cb) s_cb();
}

void settings_init(void (*changed)(void)) {
  s_cb = changed;
  int n = persist_exists(KEY_SETTINGS) ? persist_get_size(KEY_SETTINGS) : 0;
  if (n > 0 && n <= (int)sizeof g_cfg) {
    Settings tmp = g_cfg;
    persist_read_data(KEY_SETTINGS, &tmp, n);
    if (tmp.version == SETTINGS_VERSION) g_cfg = tmp;
  }
  clamp();
  app_message_register_inbox_received(inbox);
  app_message_open(256, 64);
}
