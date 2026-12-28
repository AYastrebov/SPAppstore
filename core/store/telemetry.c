/* telemetry.c - one report about the unit and the car, for each version of Homebrew, if the user agrees to it.
 *
 * What it says is all in write_report(): nothing in it names the car or its owner, and there is no number to tell cars
 * apart or to join two reports. The screen shows the very text that is sent. docs/telemetry.md is the page for users.
 *
 *   <data>\telemetry        "1" the user agreed, "0" did not; not there: was not asked yet
 *   <data>\telemetry-sent   the version that is done with: its report arrived, or the server does not want it
 *   <data>\car-reading      the version that is just reading the car's settings. Still there later: that ended it, or never came
 *                           back, and this version does not try it again
 *
 * The address comes from the build (build.py, TELEMETRY_URL). It is no secret, as everybody can read it out of the
 * program: all it can do is take a report. Without one there is no telemetry and no question. "preview" asks and shows
 * everything and sends nothing. What the server answers is not looked at, apart from its status. */
#include "util/util.h"
#include "platform/platform.h"
#include "net/net.h"
#include "store/store.h"
#include "store/internal.h"

#ifndef ST_TELEMETRY
#define ST_TELEMETRY ""
#endif
#define CAR_WAIT_MS 5000u
#define TRIES 3                                       /* for each start of the service */

static char g_url[200] = ST_TELEMETRY;
static int g_asked, g_agreed, g_wanted;
static volatile int g_reading, g_sending;
static int g_tries;
static char g_state[16] = "";                         /* "", "sent", "failed", "closed" */
static char *g_report;                                /* once it is there it stays as it is */

void telemetry_url(const char *url) { st_copy(g_url, sizeof g_url, url); }
static int preview(void) { return st_eq(g_url, "preview"); }
static int there(void) { return preview() || http_url_ok(g_url); }

static int is_version(const char *name)               /* does the file hold this version's number */
{
  char path[300], *t;
  u32 n = 0, v = 0;
  int same;
  data_path(path, sizeof path, name);
  t = pl_read_all(path, &n, 16);
  same = t && st_parse_u32(t, &v) && v == ST_VERSION_CODE;
  pl_free(t);
  return same;
}

static int put(const char *name, const char *text)
{
  char path[300];
  data_path(path, sizeof path, name);
  return pl_write_all(path, text, st_len(text));
}

static int put_version(const char *name)
{
  char t[16];
  st_fmt(t, sizeof t, "%u", (u32)ST_VERSION_CODE);
  return put(name, t);
}

void telemetry_load(void)
{
  char path[300], *t;
  u32 n = 0;
  data_path(path, sizeof path, "telemetry");
  t = pl_read_all(path, &n, 16);
  g_asked = t && (t[0] == '0' || t[0] == '1');
  g_agreed = g_asked && t[0] == '1';
  pl_free(t);
  if (is_version("telemetry-sent")) st_copy(g_state, sizeof g_state, "sent");
  if (there()) pl_log("hardware report: %s%s%s", !g_asked ? "the user was not asked yet" : g_agreed ? "agreed to" : "not wanted", g_state[0] ? ", done for this version" : "", preview() ? "; this build sends nothing" : "");
}

/* ---- the report ------------------------------------------------------------------- */

static struct { int code[CAR_CODES], year; volatile int done; } g_car;

static void car_thread(void *arg)
{
  (void)arg;
  pl_car(g_car.code, &g_car.year);
  __atomic_store_n(&g_car.done, 1, __ATOMIC_RELEASE);
}

/* the unit's own functions can wait for ever, or end the program: a thread for the one, a mark for the other */
static int read_car(void)
{
  char path[300];
  u32 t;
  if (is_version("car-reading")) { pl_log("hardware report: reading the car's settings did not end well before, so it is left out"); return 0; }
  if (put_version("car-reading")) return 0;
  if (pl_thread(car_thread, 0)) return 0;
  for (t = pl_ticks(); !__atomic_load_n(&g_car.done, __ATOMIC_ACQUIRE); pl_sleep(20))
    if (pl_ticks() - t > CAR_WAIT_MS) { pl_log("hardware report: the car's settings do not answer"); return 0; }
  data_path(path, sizeof path, "car-reading");
  pl_delete(path);
  return 1;
}

static void number(st_buf *b, const char *key, int ok, u32 v)
{
  if (ok) sb_fmt(b, "\"%s\":%u", key, v);
  else sb_fmt(b, "\"%s\":\"unknown\"", key);
}

static void text(st_buf *b, const char *key, int ok, const char *v) { sb_fmt(b, "\"%s\":\"%s\"", key, ok ? v : "unknown"); }

static void write_report(st_buf *b, int car)
{
  static const char *const CODE[CAR_CODES] = { "model_code", "engine_code", "propulsion_code", "gearbox_code", "ihu_level_code", "amplifier_code",
                                               "steering_code", "driver_display_code", "head_up_display_code", "connectivity_code" };
  const char *v = ST_VERSION;
  char t[48];
  pl_hw h;
  u32 rev = 0, structure = 0, i, one, size;
  int board, room;
  pl_hardware(&h);
  pl_lock(); one = g_st.ihu; pl_unlock();
  one = one == IHU_30 || one == IHU_31 || one == IHU_32 ? one : 0;
  board = g_st.board[0] && pl_board(&rev, &structure) == 0;       /* only a unit that was asked before: see ihu_version.c */
  for (i = 0; v[i] && v[i] != '-' && i < sizeof t - 1; i++) t[i] = v[i];
  t[i] = 0;
  sb_fmt(b, "{\"format\":1,\"homebrew\":{\"version\":\"%s\",\"channel\":\"%s\"},\"unit\":{", t, v[i] ? "beta" : "release");
  ihu_text(one, t, sizeof t);
  text(b, "ihu", one != 0, t); sb_str(b, ",");
  text(b, "ihu_from", one != 0, one == g_st.ihu_can ? "detected" : "chosen"); sb_str(b, ",");
  number(b, "board_revision", board, rev); sb_str(b, ",");
  st_fmt(t, sizeof t, "0x%08X", structure);
  text(b, "board_structure", board, t); sb_str(b, ",");
  st_fmt(t, sizeof t, "%u.%u.%u", h.os[0], h.os[1], h.os[2]);
  text(b, "windows_ce", h.os[0] != 0, t);
  sb_str(b, "},\"hardware\":{");
  st_fmt(t, sizeof t, "ARM level %u revision %u", h.cpu_level, h.cpu_revision);
  text(b, "cpu", h.cpu_level != 0, t); sb_str(b, ",");
  number(b, "cores", h.cores != 0, h.cores); sb_str(b, ",");
  st_fmt(t, sizeof t, "0x%08X", h.features);
  text(b, "cpu_features", h.features != 0, t); sb_str(b, ",");
  i = pl_exists("\\Windows\\DDI_SGX.dll") ? 1 : 0;
  if (pl_exists("\\Windows\\DDI_RGX.dll")) i |= 2;
  text(b, "gpu", i == 1 || i == 2, i == 1 ? "SGX" : "RGX"); sb_str(b, ",");
  number(b, "ram_mb", h.ram_mb != 0, h.ram_mb); sb_str(b, ",");
  number(b, "ram_free_mb", h.ram_mb != 0, h.ram_free_mb); sb_str(b, ",");
  size = 0;
  room = pl_space_mb(g_st.qt_root, &size);
  number(b, "storage_gb", room >= 0 && size != 0, (size + 512u) / 1024u); sb_str(b, ",");
  number(b, "storage_free_gb", room >= 0 && size != 0, ((u32)room + 512u) / 1024u);
  sb_str(b, "},\"car\":{");
  for (i = 0; i < CAR_CODES; i++) { number(b, CODE[i], car && g_car.code[i] >= 0, (u32)g_car.code[i]); sb_str(b, ","); }
  number(b, "year", car && g_car.year > 0, (u32)g_car.year);
  sb_str(b, "}}");
}

static int make_report(void)                          /* 1: it is there */
{
  st_buf b;
  int have;
  pl_lock(); have = g_report != 0; pl_unlock();
  if (have) return 1;
  sb_init(&b);
  write_report(&b, read_car());
  sb_add(&b, "", 1);
  if (b.failed) { sb_free(&b); return 0; }
  pl_log("hardware report: %u bytes", b.len - 1);
  for (have = 0; have < (int)b.len - 1; have += 400) { char part[401]; st_copy(part, sizeof part, b.p + have); pl_log("  %s", part); }
  pl_lock(); g_report = b.p; pl_unlock();             /* kept until the end */
  return 1;
}

static void look_thread(void *arg) { (void)arg; make_report(); g_reading = 0; }

const char *telemetry_look(void)
{
  if (!there()) return "This build sends no reports.";
  pl_lock();
  if (g_report || g_reading) { pl_unlock(); return 0; }
  g_reading = 1;
  pl_unlock();
  if (pl_thread(look_thread, 0)) { g_reading = 0; return "Out of memory."; }
  return 0;
}

/* ---- sending ---------------------------------------------------------------------- */

static int nothing(void *ctx, const u8 *p, u32 n) { (void)ctx; (void)p; (void)n; return 0; }       /* the answer is not used */
static int give_way(void) { return !g_agreed || job_waits() || net_wanted(); }

static void say(const char *state)
{
  pl_lock(); st_copy(g_state, sizeof g_state, state); pl_unlock();
}

static void send_thread(void *arg)
{
  st_sink s;
  char err[200];
  u32 t;
  (void)arg;
  for (t = pl_ticks(); g_reading && pl_ticks() - t < 2 * CAR_WAIT_MS; ) pl_sleep(50);
  if (make_report() && g_agreed) {
    memset(&s, 0, sizeof s);
    s.data = nothing; s.max = 4096;
    s.post = g_report; s.post_len = st_len(g_report);
    err[0] = 0;
    net_begin();
    http_background(give_way);
    http_get(g_url, &s, err, sizeof err);
    http_background(0);
    net_end();
    /* 410: no more reports are wanted. 400 and 413: this version's are not understood */
    if (s.status == 200 || s.status == 410 || s.status == 400 || s.status == 413) {
      put_version("telemetry-sent");
      say(s.status == 200 ? "sent" : "closed");
      pl_log("hardware report: %s", s.status == 200 ? "sent" : "the server does not want it; this version does not try again");
    } else { say("failed"); pl_log("hardware report: not sent: %s", err); }
  }
  g_sending = 0;
}

static void send_it(void)
{
  int go;
  pl_lock();
  go = there() && !preview() && g_agreed && !g_sending && g_tries < TRIES && !st_eq(g_state, "sent") && !st_eq(g_state, "closed");
  if (go) { g_sending = 1; g_tries++; }
  pl_unlock();
  if (go && pl_thread(send_thread, 0)) g_sending = 0;
}

void telemetry_wanted(void) { g_wanted = 1; }         /* the refresh that starts now was asked for by the screen */
void telemetry_after_refresh(void) { if (g_wanted) { g_wanted = 0; send_it(); } }

const char *telemetry_set(int on)
{
  if (!there()) return "This build sends no reports.";
  if (put("telemetry", on ? "1" : "0")) return "The choice could not be saved.";
  pl_lock(); g_asked = 1; g_agreed = on; pl_unlock();
  pl_log("hardware report: %s", on ? "the user agreed" : "the user does not want it");
  if (on) send_it();
  return 0;
}

/* with the lock held */
void telemetry_json(st_buf *b)
{
  if (!there()) { sb_str(b, ",\"telemetry\":null"); return; }
  sb_fmt(b, ",\"telemetry\":{\"preview\":%s,\"asked\":%s,\"on\":%s,\"state\":\"%s\",\"report\":", preview() ? "true" : "false", g_asked ? "true" : "false", g_agreed ? "true" : "false", g_state);
  sb_json(b, g_report ? g_report : "");
  sb_str(b, "}");
}
