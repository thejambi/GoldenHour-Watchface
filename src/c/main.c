// Golden Hour: a clock wound around the golden spiral.
//
// The dial is baked (tools/make_dial.py) as one byte per pixel: two bits of
// ink, six bits of "which second's sector am I in". Each frame is composed in
// a buffer the size of the dial: every pixel holds an index, ink 0-3 plus 4
// inside the wedge; hands raise the ink; then indices become colours on the way
// to the framebuffer. Hands therefore antialias against the wedge and dial
// without any blending, and the framebuffer's shape (square, round, one bit)
// only matters in blit().
#include <pebble.h>
#include "settings.h"
#include "dial_gen.h"

#define SHAKE_SECS 30
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))

static Window *s_win;
static Layer *s_layer;
static uint8_t *s_dial, *s_date, *s_buf;
static struct tm s_now;
static int s_shake_left;          // seconds of second hand still owed to a shake

#ifdef PBL_COLOR
// Ink 0-3 on the ground, then ink 0-3 on the wedge.
static const uint8_t THEMES[TH_COUNT][8] = {
  // Pure blue looks garish as RGB; on the watch's panel it lands on cobalt.
  { GColorBlueARGB8, GColorVeryLightBlueARGB8, GColorBabyBlueEyesARGB8, GColorWhiteARGB8,
    GColorVeryLightBlueARGB8, GColorBabyBlueEyesARGB8, GColorBabyBlueEyesARGB8, GColorWhiteARGB8 },
  { GColorBlackARGB8, GColorDarkGrayARGB8, GColorLightGrayARGB8, GColorWhiteARGB8,
    GColorOxfordBlueARGB8, GColorLibertyARGB8, GColorLightGrayARGB8, GColorWhiteARGB8 },
  { GColorBulgarianRoseARGB8, GColorRoseValeARGB8, GColorMelonARGB8, GColorPastelYellowARGB8,
    GColorDarkCandyAppleRedARGB8, GColorRoseValeARGB8, GColorMelonARGB8, GColorPastelYellowARGB8 },
  { GColorWhiteARGB8, GColorLightGrayARGB8, GColorLibertyARGB8, GColorOxfordBlueARGB8,
    GColorCelesteARGB8, GColorCadetBlueARGB8, GColorLibertyARGB8, GColorOxfordBlueARGB8 },
  // Golden: orange turns peach on the panel, so yellow is the gold here and
  // the orange is kept for the wedge, as low sun.
  { GColorYellowARGB8, GColorLimerickARGB8, GColorWindsorTanARGB8, GColorBulgarianRoseARGB8,
    GColorChromeYellowARGB8, GColorWindsorTanARGB8, GColorWindsorTanARGB8, GColorBulgarianRoseARGB8 },
};
#endif

// ---------------------------------------------------------------------------
// Ink. Coordinates are 1/16 px; a pixel's centre is at +8.
// ---------------------------------------------------------------------------
// Buffer row for screen row y, offset so it can be indexed by screen x.
static inline uint8_t *row_at(int y) {
  return s_buf + (y - DIAL_Y) * DIAL_W - DIAL_X;
}
#define X_MIN DIAL_X
#define X_MAX (DIAL_X + DIAL_W - 1)
#define Y_MIN DIAL_Y
#define Y_MAX (DIAL_Y + DIAL_H - 1)

static inline void ink(uint8_t *row, int x, int lev) {
  if ((row[x] & 3) < lev) row[x] = (row[x] & 4) | lev;
}

// Coverage from how far (1/16 px) a pixel centre is inside an edge.
static inline int lev_of(int inside) {
#ifdef PBL_BW
  // No greys. 2 is a halo: it keeps the wedge's dither off the stroke.
  return inside >= 0 ? 3 : inside >= -16 ? 2 : 0;
#endif
  int c = inside + 8;
  return c <= 2 ? 0 : c >= 14 ? 3 : (c * 3 + 8) / 16;
}

typedef struct { int32_t s, c; } Dir;   // sin, cos in 1/65536
static Dir dir_of(int32_t a) { return (Dir){ sin_lookup(a), cos_lookup(a) }; }

#define REACH PBL_IF_COLOR_ELSE(8, 16)   // how far past its edge a shape inks

// A bar along `d` from distance a to b, half-width hw. If `hollow`, only its
// one-pixel border is inked and the inside is cleared to bare ground.
static void bar(Dir d, int a, int b, int hw, bool hollow) {
  int x0 = POLE_X + a * d.s / TRIG_MAX_RATIO, x1 = POLE_X + b * d.s / TRIG_MAX_RATIO;
  int y0 = POLE_Y - a * d.c / TRIG_MAX_RATIO, y1 = POLE_Y - b * d.c / TRIG_MAX_RATIO;
  int pad = hw + 24;
  int px0 = MAX((MIN(x0, x1) - pad) >> 4, X_MIN), px1 = MIN((MAX(x0, x1) + pad) >> 4, X_MAX);
  int py0 = MAX((MIN(y0, y1) - pad) >> 4, Y_MIN), py1 = MIN((MAX(y0, y1) + pad) >> 4, Y_MAX);
  for (int y = py0; y <= py1; y++) {
    uint8_t *row = row_at(y);
    int dy = (y << 4) + 8 - POLE_Y;
    for (int x = px0; x <= px1; x++) {
      int dx = (x << 4) + 8 - POLE_X;
      int off = (dx * d.c + dy * d.s) >> 16;          // across the bar
      int in = hw - abs(off);
      if (in <= -REACH) continue;
      int along = (dx * d.s - dy * d.c) >> 16;
      in = MIN(in, MIN(along - a, b - along));
      if (in <= -REACH) continue;
      if (hollow && in > 16) { row[x] = (row[x] & 4) | PBL_IF_COLOR_ELSE(0, 2); continue; }
      ink(row, x, lev_of(in));
    }
  }
}

static int isqrt(int v) {
  int r = 0;
  for (int b = 1 << 14; b; b >>= 1) if ((r + b) * (r + b) <= v) r += b;
  return r;
}

static void disc(int cx, int cy, int r, bool erase) {
  int n = (r >> 4) + 2;
  for (int y = (cy >> 4) - n; y <= (cy >> 4) + n; y++) {
    if (y < Y_MIN || y > Y_MAX) continue;
    uint8_t *row = row_at(y);
    for (int x = MAX((cx >> 4) - n, X_MIN); x <= MIN((cx >> 4) + n, X_MAX); x++) {
      int dx = (x << 4) + 8 - cx, dy = (y << 4) + 8 - cy;
      int l = lev_of(r - isqrt(dx * dx + dy * dy));
      if (!erase) ink(row, x, l);
      else if (PBL_IF_COLOR_ELSE((row[x] & 3) > 3 - l, l == 3))
        row[x] = (row[x] & 4) | PBL_IF_COLOR_ELSE(3 - l, 2);
    }
  }
}

static int glyph(int g, int x, int y) {
  const uint8_t *p = s_date + DATE_G[g].off;
  for (int j = 0; j < DATE_H; j++) {
    uint8_t *row = row_at(y + j);
    for (int i = 0; i < DATE_G[g].w; i++, p++) ink(row, x + i, *p);
  }
  return x + DATE_G[g].w;
}

static void draw_date(void) {
  int g = s_now.tm_wday % 7, d = s_now.tm_mday;
  glyph(g, DATE_CX - DATE_G[g].w / 2, DATE_Y1);
  int a = 7 + d / 10, b = 7 + d % 10;
  int w = DATE_G[b].w + (d > 9 ? DATE_G[a].w : 0);
  int x = DATE_CX - w / 2;
  if (d > 9) x = glyph(a, x, DATE_Y2);
  glyph(b, x, DATE_Y2);
}

// ---------------------------------------------------------------------------
static bool seconds_shown(void) {
  return g_cfg.seconds == SEC_EVERY || g_cfg.seconds == SEC_FIVE ||
         (g_cfg.seconds == SEC_SHAKE && s_shake_left > 0);
}

// Indices to pixels, whatever shape the framebuffer is.
static void blit(GContext *ctx) {
  GBitmap *fb = graphics_capture_frame_buffer(ctx);
  if (!fb) return;
  int h = gbitmap_get_bounds(fb).size.h;
#ifdef PBL_COLOR
  const uint8_t *pal = THEMES[g_cfg.theme];
#endif
  for (int y = 0; y < h; y++) {
    GBitmapDataRowInfo info = gbitmap_get_data_row_info(fb, y);
    bool on = y >= Y_MIN && y <= Y_MAX;
    const uint8_t *row = on ? row_at(y) : NULL;
    int x0 = MAX(info.min_x, X_MIN), x1 = MIN(info.max_x, X_MAX);
#ifdef PBL_COLOR
    memset(info.data + info.min_x, pal[0], info.max_x - info.min_x + 1);
    if (on) for (int x = x0; x <= x1; x++) info.data[x] = pal[row[x] & 7];
#else
    // One bit: ink is solid, the wedge a 25% dither, everything else ground.
    uint8_t ground = g_cfg.light_ground ? 0xFF : 0;
    memset(info.data + info.min_x / 8, ground, (info.max_x - info.min_x) / 8 + 1);
    if (on) for (int x = x0; x <= x1; x++) {
      bool lit = (row[x] & 3) == 3 || (row[x] == 4 && ((x + 2 * (y & 1)) & 3) == 0);
      if (lit) info.data[x >> 3] ^= 1 << (x & 7);
    }
#endif
  }
  graphics_release_frame_buffer(ctx, fb);
}

static void draw(Layer *layer, GContext *ctx) {
  if (!s_dial || !s_buf) return;
  int min = s_now.tm_min, sec = s_now.tm_sec % 60;
  if (g_cfg.seconds == SEC_FIVE) sec -= sec % 5;
  bool secs = seconds_shown();
  int wedge = secs ? sec : min;

  // 1. the dial, as indices
  for (int i = 0; i < DIAL_W * DIAL_H; i++)
    s_buf[i] = (s_dial[i] & 3) | ((s_dial[i] >> 2) < wedge ? 4 : 0);
  if (g_cfg.show_date && s_date) draw_date();

  // 2. the hands, each as long as the spiral allows where it points
  int h12 = (s_now.tm_hour % 12) * 60 + min;            // 0..719
  int i = h12 / 12, f = h12 % 12;
  int hr = RADIUS[i] + (RADIUS[i + 1] - RADIUS[i]) * f / 12;
  bar(dir_of(TRIG_MAX_ANGLE * h12 / 720), 40, hr * PCT_HOUR / 100, 40, true);
  bar(dir_of(TRIG_MAX_ANGLE * min / 60), 40, RADIUS[min] * PCT_MIN / 100, 19, false);
  if (secs) {
    Dir d = dir_of(TRIG_MAX_ANGLE * sec / 60);
    int r = RADIUS[sec] * PERMILLE_SEC / 1000;
    bar(d, 40, r, 9, false);
    disc(POLE_X + r * d.s / TRIG_MAX_RATIO, POLE_Y - r * d.c / TRIG_MAX_RATIO,
         28 + r / 150, false);
  }
  disc(POLE_X, POLE_Y, 58, false);
  disc(POLE_X, POLE_Y, 24, true);

  blit(ctx);
}

// ---------------------------------------------------------------------------
static void on_tick(struct tm *t, TimeUnits changed);

static void subscribe(void) {
  tick_timer_service_subscribe(seconds_shown() ? SECOND_UNIT : MINUTE_UNIT, on_tick);
}

static void on_tick(struct tm *t, TimeUnits changed) {
  s_now = *t;
  if (g_cfg.seconds == SEC_SHAKE && s_shake_left > 0 && --s_shake_left == 0) {
    subscribe();                                        // back to once a minute
  } else if (g_cfg.seconds == SEC_FIVE && t->tm_sec % 5 && !(changed & MINUTE_UNIT)) {
    return;
  }
  layer_mark_dirty(s_layer);
}

static void refresh(void) {
  time_t t = time(NULL);
  s_now = *localtime(&t);
  layer_mark_dirty(s_layer);
}

static void on_shake(AccelAxisType axis, int32_t direction) {
  s_shake_left = SHAKE_SECS;
  subscribe();
  refresh();
}

static void apply_settings(void) {
  s_shake_left = 0;
  accel_tap_service_unsubscribe();
  if (g_cfg.seconds == SEC_SHAKE) accel_tap_service_subscribe(on_shake);
  subscribe();
  refresh();
}

static uint8_t *load(uint32_t id) {
  ResHandle h = resource_get_handle(id);
  size_t n = resource_size(h);
  uint8_t *b = malloc(n);
  if (b) resource_load(h, b, n);
  else APP_LOG(APP_LOG_LEVEL_ERROR, "no memory for resource %d", (int)id);
  return b;
}

int main(void) {
  s_dial = load(RESOURCE_ID_DIAL);
  s_date = load(RESOURCE_ID_DATE);
  s_buf = malloc(DIAL_W * DIAL_H);
  s_win = window_create();
  Layer *root = window_get_root_layer(s_win);
  s_layer = layer_create(layer_get_bounds(root));
  layer_set_update_proc(s_layer, draw);
  layer_add_child(root, s_layer);
  settings_init(apply_settings);
  apply_settings();
  window_stack_push(s_win, false);
  app_event_loop();
  tick_timer_service_unsubscribe();
  accel_tap_service_unsubscribe();
  layer_destroy(s_layer);
  window_destroy(s_win);
  free(s_dial);
  free(s_date);
  free(s_buf);
}
