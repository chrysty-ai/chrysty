// Everything behind Chrysty.h, in one file with nothing to install. C99 (it is C++ too, for a project that wants it so).
//
// Three threads: the line's (it talks with Chrysty, and stops the product), the work's (your functions, one at a time)
// and the looks' (what your product reads and sees). Only the line's thread touches the connection: the others leave it what to
// send. The same rules as the Python and TypeScript kits (docs/protocol.md).
//
// The same file runs on a computer and on an ESP32: only "This computer" below differs. An address with https is sealed
// (TLS) by what is there already: Windows' own, an ESP32's own, OpenSSL on Linux and macOS.
#if defined(ARDUINO) && !defined(ESP_PLATFORM)
#error "Chrysty runs on the ESP32 boards. Plug another board into a computer: skills/chrysty/python.md, A board."
#endif

#if defined(_WIN32)
#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif
#define _CRT_RAND_S
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#define SECURITY_WIN32
#elif !defined(ESP_PLATFORM)
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE
#endif
#endif

#include "Chrysty.h"

#include <locale.h>
#include <math.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(_WIN32)
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <conio.h>
#include <process.h>
#include <security.h>
#include <schannel.h>
#if defined(_MSC_VER)
#pragma comment(lib, "ws2_32.lib")
#endif
#else
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <pthread.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#if defined(ESP_PLATFORM)
#include <esp_crt_bundle.h>
#include <esp_heap_caps.h>
#include <esp_netif.h>
#include <esp_pthread.h>
#include <esp_random.h>
#include <esp_timer.h>
#include <esp_tls.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <nvs.h>
#include <nvs_flash.h>
#include <sys/select.h>
#else
#include <dlfcn.h>
#include <poll.h>
#include <sys/select.h>
#include <sys/stat.h>
#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif
#endif
#endif

enum {
  CANS = 50, ARGS = 8, NAME = 32, CAN_ABOUT = 300, CAN_SECONDS = 600, VALUES = 100, VALUE_TEXT = 60,
  READS = 32, READ_NAME = 40, READ_ABOUT = 200, READ_TEXT = 120, READS_PER_MESSAGE = 20,
  TELLS = 30, DETAILS = 2048, EVENTS_KEPT = 100, WAITING = 20, MESSAGES_PER_SECOND = 20, RULES = 30, RULE_REST_MS = 5000,
  TOLD_REST_MS = 300,
  HELLO_MS = 10000, ANSWER_MS = 10000, STOP_AFTER_MS = 2000, STOP_EARLY_MS = 30, PING_MOVING_MS = 500, PING_IDLE_MS = 5000,
  PHOTO_MOST = 524288, PHOTO_MS = 6000,
#if defined(ESP_PLATFORM)
  MESSAGE_MOST = 65536, PIECE = 1024, STACK = 10240  // a chip has little memory: your functions run on a stack of 10 KB
#else
  MESSAGE_MOST = 1 << 20, PIECE = 4096
#endif
};
// Why the line closed. NEW_KEY: we close it, to open it again with the key it has just given.
enum { LOST = 0, NEW_KEY = 1, REPLACED = 4001, BAD_KEY = 4003, REMOVED = 4004, OFF = 4009, BAD_HELLO = 4010, CLAIMED = 4012, RELEASED = 4013 };
enum { NOTHING, NUMBER, YES_NO, TEXT };
// Many small boards have one port for their microphone and their loudspeaker. So on a chip, your two functions of sound are
// never called at the same moment, unless your microphone takes its own voice out of what it hears (chrysty_interrupt).
#if defined(ESP_PLATFORM) && !defined(CHRYSTY_ONE_PORT)
#define CHRYSTY_ONE_PORT 1
#elif !defined(CHRYSTY_ONE_PORT)
#define CHRYSTY_ONE_PORT 0
#endif
// The sound of a talk: 16 bits, one channel. A piece is 20 thousandths of a second long, and a message at most two.
enum {
  SOUND_RATE = 16000, SOUND_PIECE = SOUND_RATE / 50, SOUND_MESSAGE = SOUND_PIECE * 2,
  LEAD_MS = 250,       // how much of its voice your loudspeaker is given before it is heard: so a stop is quick
  TAIL = 2048,         // samples of silence after what it said: a program that plays keeps the last ones until it has so many
  ROOM_MS = 400,       // how long a voice goes on in a room
  THINKS_MS = 20000,   // how long it may look as if it thinks, with no answer
  WHERE_MS = 12000,    // how long the line has to say where the talk is
  AGAIN_MS = 1200,     // asked for again just after the last one: a moment later, it may
  NO_SOUND_MS = 3000,  // a microphone that gives nothing for so long gives none
  EARS_STACK = 6144    // on a chip: your two functions of sound run on a stack of 6 KB each
};
// What it does, and how it feels: for its face.
enum { IDLE, LISTENING, THINKING, SPEAKING };
static const char *const DOES[] = {"idle", "listening", "thinking", "speaking"};
static const char *const FEELS[] = {"neutral", "happy", "laughing", "loving", "sad", "angry", "surprised", "confused", "sleepy", "winking"};

// --- This computer: threads, time, files ---

#if defined(_WIN32)
typedef SOCKET connection;
typedef CRITICAL_SECTION mutex;
typedef CONDITION_VARIABLE condition;
typedef HANDLE thread;
#define NOBODY INVALID_SOCKET
#define THREAD(NAME) static unsigned __stdcall NAME(void *given)
#define THREAD_END return 0
typedef unsigned(__stdcall *thread_body)(void *);
static void lock_it(mutex *m) { EnterCriticalSection(m); }
static void unlock_it(mutex *m) { LeaveCriticalSection(m); }
static void make_locks(mutex *m, condition *c) { InitializeCriticalSection(m); InitializeConditionVariable(c); }
static void drop_locks(mutex *m, condition *c) { (void)c; DeleteCriticalSection(m); }
static void wait_wake(condition *c, mutex *m) { SleepConditionVariableCS(c, m, INFINITE); }
static void wake(condition *c) { WakeAllConditionVariable(c); }
static int start_thread(thread *t, thread_body body, void *given, int stack) { (void)stack; return (*t = (HANDLE)_beginthreadex(NULL, 0, body, given, 0, NULL)) != 0; }
static void end_thread(thread t) { WaitForSingleObject(t, INFINITE); CloseHandle(t); }
static uint64_t this_thread(void) { return GetCurrentThreadId(); }
static uint64_t now_ms(void) { return GetTickCount64(); }
static void pause_ms(int ms) { Sleep((DWORD)ms); }
static void hang_up(connection c) { closesocket(c); }
static int would_wait(void) { int e = WSAGetLastError(); return e == WSAEWOULDBLOCK || e == WSAEINPROGRESS; }
#else
typedef int connection;
typedef pthread_mutex_t mutex;
typedef pthread_cond_t condition;
typedef pthread_t thread;
#define NOBODY (-1)
#define THREAD(NAME) static void *NAME(void *given)
#define THREAD_END return NULL
typedef void *(*thread_body)(void *);
static void lock_it(mutex *m) { pthread_mutex_lock(m); }
static void unlock_it(mutex *m) { pthread_mutex_unlock(m); }
static void make_locks(mutex *m, condition *c) { pthread_mutex_init(m, NULL); pthread_cond_init(c, NULL); }
static void drop_locks(mutex *m, condition *c) { pthread_cond_destroy(c); pthread_mutex_destroy(m); }
static void wait_wake(condition *c, mutex *m) { pthread_cond_wait(c, m); }
static void wake(condition *c) { pthread_cond_broadcast(c); }
static void end_thread(thread t) { pthread_join(t, NULL); }
#if defined(ESP_PLATFORM)
static int start_thread(thread *t, thread_body body, void *given, int stack) {
  esp_pthread_cfg_t how = esp_pthread_get_default_config();
  esp_pthread_cfg_t yours;
  int mine = esp_pthread_get_cfg(&yours) != ESP_OK, made;
  how.stack_size = stack ? stack : STACK;
  how.thread_name = "chrysty";
  esp_pthread_set_cfg(&how);
  made = !pthread_create(t, NULL, body, given);
  how = esp_pthread_get_default_config();
  esp_pthread_set_cfg(mine ? &how : &yours);  // the threads you start yourself stay as you made them
  return made;
}
static uint64_t this_thread(void) { return (uint64_t)(uintptr_t)xTaskGetCurrentTaskHandle(); }
static uint64_t now_ms(void) { return (uint64_t)esp_timer_get_time() / 1000; }
// Its Wi-Fi, or its cable, has given it an address. Before that, nothing here may be asked of it.
static int on_a_network(void) {
  esp_netif_t *one = esp_netif_get_default_netif();
  esp_netif_ip_info_t ip;
  return one && esp_netif_is_netif_up(one) && esp_netif_get_ip_info(one, &ip) == ESP_OK && ip.ip.addr != 0;
}
static void pause_ms(int ms) { vTaskDelay(ms > (int)portTICK_PERIOD_MS ? (TickType_t)(ms / (int)portTICK_PERIOD_MS) : 1); }
#else
static int start_thread(thread *t, thread_body body, void *given, int stack) { (void)stack; return !pthread_create(t, NULL, body, given); }
static uint64_t this_thread(void) { return (uint64_t)(uintptr_t)pthread_self(); }
static uint64_t now_ms(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return (uint64_t)t.tv_sec * 1000 + (uint64_t)t.tv_nsec / 1000000;
}
static void pause_ms(int ms) {
  struct timespec t;
  t.tv_sec = ms / 1000;
  t.tv_nsec = (long)(ms % 1000) * 1000000;
  nanosleep(&t, NULL);
}
#endif
static void hang_up(connection c) { close(c); }
static int would_wait(void) { return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINPROGRESS || errno == EINTR; }
#endif

static void *need(void *memory) {
  if (memory) return memory;
  fputs("chrysty: no memory left\n", stderr);
  abort();
}

static void randomly(unsigned char *out, size_t count) {
  size_t i, got = 0;
#if defined(_WIN32)
  for (; got < count; got++) {
    unsigned int word;
    if (rand_s(&word)) break;
    out[got] = (unsigned char)word;
  }
#elif defined(ESP_PLATFORM)
  esp_fill_random(out, got = count);
#else
  FILE *file = fopen("/dev/urandom", "rb");
  if (file) {
    got = fread(out, 1, count, file);
    fclose(file);
  }
#endif
  for (i = got; i < count; i++) out[i] = (unsigned char)(now_ms() >> (i % 5) ^ (uintptr_t)out >> 4 ^ i * 151);
}

// --- Texts ---

typedef struct {
  char *data;
  size_t length, room;
} text;

static const text NEW = {NULL, 0, 0};

static void put_bytes(text *to, const void *bytes, size_t count) {
  if (to->length + count + 1 > to->room) {
    to->room = (to->length + count + 1) * 2;
    to->data = (char *)need(realloc(to->data, to->room));
  }
  if (count) memcpy(to->data + to->length, bytes, count);
  to->length += count;
  to->data[to->length] = 0;
}
static void put(text *to, const char *words) { put_bytes(to, words, strlen(words)); }

// The bytes of the UTF-8 letter that starts here, or 0 when it isn't one.
static size_t letter(const char *words) {
  const unsigned char *at = (const unsigned char *)words;
  size_t more = at[0] < 0x80 ? 0 : at[0] >= 0xC2 && at[0] <= 0xDF ? 1 : at[0] >= 0xE0 && at[0] <= 0xEF ? 2 : at[0] >= 0xF0 && at[0] <= 0xF4 ? 3 : 9, i;
  if (more == 9) return 0;
  for (i = 1; i <= more; i++)
    if ((at[i] & 0xC0) != 0x80) return 0;
  if ((at[0] == 0xE0 && at[1] < 0xA0) || (at[0] == 0xED && at[1] > 0x9F) || (at[0] == 0xF0 && at[1] < 0x90) || (at[0] == 0xF4 && at[1] > 0x8F)) return 0;
  return more + 1;
}

// A copy of at most `most` letters. What isn't UTF-8 (an old accent) becomes "?": the line would refuse all of it.
static char *copy(const char *words, size_t most) {
  text to = NEW;
  put(&to, "");
  for (; words && *words && most; most--) {
    size_t bytes = letter(words);
    if (bytes) put_bytes(&to, words, bytes);
    else put(&to, "?");
    words += bytes ? bytes : 1;
  }
  return to.data;
}

static void put_quoted(text *to, const char *words) {
  put(to, "\"");
  for (; words && *words; words++) {
    unsigned char c = (unsigned char)*words;
    if (c == '"' || c == '\\') put(to, "\\");
    if (c < 0x20) {
      char code[8];
      snprintf(code, sizeof code, "\\u%04x", c);
      put(to, code);
    } else put_bytes(to, words, 1);
  }
  put(to, "\"");
}

static void put_number(text *to, double value) {
  char digits[48], *from, *out;
  if (value - value != 0) {  // not a number, or endless
    put(to, "null");
    return;
  }
  snprintf(digits, sizeof digits, "%.15g", value);
  if (strtod(digits, NULL) != value) snprintf(digits, sizeof digits, "%.17g", value);
  // A program set to French or German writes 0,5 here: JSON wants 0.5.
  for (from = out = digits; *from; from++) {
    if (strchr("+-0123456789eE", *from)) *out++ = *from;
    else if (out == digits || out[-1] != '.') *out++ = '.';
  }
  *out = 0;
  put(to, digits);
}

// --- JSON, as far as it is needed. What comes from outside is never trusted to be right. ---

static const char *spaces(const char *at) {
  while (*at == ' ' || *at == '\t' || *at == '\n' || *at == '\r') at++;
  return at;
}

// The first character after the value that starts here, or NULL when it isn't JSON.
static const char *after(const char *at, int deep) {
  at = spaces(at);
  if (*at == '"') {
    for (at++; *at != '"'; at++) {
      if ((unsigned char)*at < 0x20) return NULL;
      if (*at == '\\' && !*++at) return NULL;
    }
    return at + 1;
  }
  if (*at == '{' || *at == '[') {
    const char end = *at == '{' ? '}' : ']';
    if (deep > 20) return NULL;
    at = spaces(at + 1);
    if (*at == end) return at + 1;
    for (;;) {
      if (end == '}') {
        if (*at != '"' || !(at = after(at, deep + 1))) return NULL;
        at = spaces(at);
        if (*at++ != ':') return NULL;
      }
      if (!(at = after(at, deep + 1))) return NULL;
      at = spaces(at);
      if (*at == end) return at + 1;
      if (*at++ != ',') return NULL;
      at = spaces(at);
    }
  }
  if (!strncmp(at, "true", 4) || !strncmp(at, "null", 4)) return at + 4;
  if (!strncmp(at, "false", 5)) return at + 5;
  if (*at != '-' && (*at < '0' || *at > '9')) return NULL;
  while (*at && strchr("+-.0123456789eE", *at)) at++;
  return at;
}

// Where the next member starts ("name": value), or NULL after the last one.
static const char *next_member(const char *at, int first) {
  at = spaces(at);
  if (*at != (first ? '{' : ',')) return NULL;
  at = spaces(at + 1);
  return *at == '"' ? at : NULL;
}
static const char *value_at(const char *name) {
  const char *at = after(name, 0);
  if (!at || *(at = spaces(at)) != ':') return NULL;
  return spaces(at + 1);
}
// Where a member's value starts, or NULL.
static const char *member(const char *object, const char *name) {
  const char *at, *value;
  size_t length = strlen(name);
  if (!object) return NULL;
  for (at = next_member(object, 1); at; at = next_member(at, 0)) {
    if (!(value = value_at(at))) return NULL;
    if (!strncmp(at + 1, name, length) && at[length + 1] == '"') return value;
    if (!(at = after(value, 0))) return NULL;
  }
  return NULL;
}

// Where the next one of a list starts, or NULL after the last one.
static const char *next_one(const char *at, int first) {
  if (!at || *(at = spaces(at)) != (first ? '[' : ',')) return NULL;
  at = spaces(at + 1);
  return *at == ']' ? NULL : at;
}

static long hex4(const char *at) {
  long code = 0;
  int i;
  for (i = 0; i < 4; i++) {
    char c = at[i];
    if (c >= '0' && c <= '9') code = code * 16 + (c - '0');
    else if ((c | 32) >= 'a' && (c | 32) <= 'f') code = code * 16 + ((c | 32) - 'a' + 10);
    else return -1;
  }
  return code;
}

// A JSON text as a C one, `most` letters at most; "" when the value isn't a text.
static char *words_of(const char *value, size_t most) {
  text to = NEW;
  char *clean;
  put(&to, "");
  if (value && *value == '"') {
    for (value++; *value && *value != '"'; value++) {
      long code;
      if (*value != '\\') {
        put_bytes(&to, value, 1);
        continue;
      }
      value++;
      if (*value != 'u') {
        const char *kinds = "nrtbf", *known = *value ? strchr(kinds, *value) : NULL;
        if (!*value) break;
        put_bytes(&to, known ? &"\n\r\t\b\f"[known - kinds] : value, 1);
        continue;
      }
      if ((code = hex4(value + 1)) < 0) break;
      value += 4;
      if (code >= 0xD800 && code < 0xDC00 && value[1] == '\\' && value[2] == 'u') {
        long low = hex4(value + 3);
        if (low >= 0xDC00 && low < 0xE000) {
          code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00);
          value += 6;
        }
      }
      if (code) {
        unsigned char utf8[4];
        size_t bytes = code < 0x80 ? 1 : code < 0x800 ? 2 : code < 0x10000 ? 3 : 4, i;
        for (i = bytes - 1; i > 0; i--, code >>= 6) utf8[i] = (unsigned char)(0x80 | (code & 0x3F));
        utf8[0] = (unsigned char)(bytes == 1 ? code : bytes == 2 ? 0xC0 | code : bytes == 3 ? 0xE0 | code : 0xF0 | code);
        put_bytes(&to, utf8, bytes);
      }
    }
  }
  clean = copy(to.data, most);
  free(to.data);
  return clean;
}

static double number_of(const char *words, double otherwise) {
  char digits[64], *end;
  size_t length = 0;
  double value;
  words = words ? spaces(words) : "";
  for (; *words && strchr("+-.0123456789eE", *words) && length < sizeof digits - 8; words++) {
    // The other way round: this program may read 0,5.
    if (*words == '.') length += (size_t)snprintf(digits + length, 8, "%.6s", localeconv()->decimal_point);
    else digits[length++] = *words;
  }
  digits[length] = 0;
  if (!length || *spaces(words) > ' ') return otherwise;
  value = strtod(digits, &end);
  return *end || value - value != 0 ? otherwise : value;
}
// The same, for a value inside a message.
static double number_at(const char *value, double otherwise) {
  double number;
  char *digits;
  const char *end = value ? after(value, 0) : NULL;
  text part = NEW;
  if (!end || (*value != '-' && (*value < '0' || *value > '9'))) return otherwise;
  put_bytes(&part, value, (size_t)(end - value));
  digits = part.data;
  number = number_of(digits, otherwise);
  free(digits);
  return number;
}

// --- SHA-1 (what a WebSocket's answer is checked with, and the name of the key's file) and base 64 ---

static void sha1(const void *given, size_t length, unsigned char out[20]) {
  const unsigned char *data = (const unsigned char *)given;
  uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
  size_t blocks = (length + 8) / 64 + 1, block, i;
#define LEFT(X, BY) ((X) << (BY) | (X) >> (32 - (BY)))
  for (block = 0; block < blocks; block++) {
    uint32_t w[80], a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
    for (i = 0; i < 64; i++) {
      size_t at = block * 64 + i;
      uint32_t byte = at < length ? data[at] : at == length ? 0x80 : at >= blocks * 64 - 8 ? (uint32_t)((uint64_t)length * 8 >> (blocks * 64 - 1 - at) * 8) & 255 : 0;
      w[i / 4] = i % 4 ? w[i / 4] << 8 | byte : byte;
    }
    for (i = 16; i < 80; i++) w[i] = LEFT(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    for (i = 0; i < 80; i++) {
      uint32_t f = i < 20 ? ((b & c) | (~b & d)) + 0x5A827999 : i < 40 ? (b ^ c ^ d) + 0x6ED9EBA1 : i < 60 ? ((b & c) | (b & d) | (c & d)) + 0x8F1BBCDC : (b ^ c ^ d) + 0xCA62C1D6;
      uint32_t next = LEFT(a, 5) + f + e + w[i];
      e = d, d = c, c = LEFT(b, 30), b = a, a = next;
    }
    h[0] += a, h[1] += b, h[2] += c, h[3] += d, h[4] += e;
  }
#undef LEFT
  for (i = 0; i < 20; i++) out[i] = (unsigned char)(h[i / 4] >> (24 - i % 4 * 8));
}

static void base64(const unsigned char *data, size_t length, char *out) {
  static const char letters[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  size_t i;
  for (i = 0; i < length; i += 3) {
    uint32_t three = (uint32_t)data[i] << 16 | (i + 1 < length ? (uint32_t)data[i + 1] << 8 : 0) | (i + 2 < length ? data[i + 2] : 0);
    *out++ = letters[three >> 18];
    *out++ = letters[three >> 12 & 63];
    *out++ = i + 1 < length ? letters[three >> 6 & 63] : '=';
    *out++ = i + 2 < length ? letters[three & 63] : '=';
  }
  *out = 0;
}

// --- A product ---

struct can {
  char name[NAME + 1], args[ARGS][NAME + 1];
  char *about, *one_of[ARGS];  // "espresso|latte", or NULL
  const char *kinds[ARGS];
  int count, risky, moves, seconds;
  void (*run)(ChrystyCall *, void *);
  void *data;
};
struct read {
  char name[READ_NAME + 1];
  char *about;  // NULL for one that only comes with chrysty_now
  double (*number)(void *);
  const char *(*words)(void *);
  int (*yes_no)(void *);
  void *data;
  uint64_t every, looked_at;
  int looked, known, unsent, kind;
  double value;
  char *text;
};
struct tell {
  char name[READ_NAME + 1];
  char *about;
};
// A function of yours that is told something: why it stops, or the code of one that nobody has yet.
struct told {
  void (*run)(const char *, void *);
  void *data;
};
struct given {
  int kind;
  double number;
  char *text;
};
struct ChrystyCall {
  Chrysty *product;
  struct can *can;
  struct ChrystyCall *next;
  char *id, *answer;
  struct given given[ARGS];
  uint64_t limit, until;
  int rule, failed, answered, stopping;  // rule: nobody asked, one of its own rules did
};
// "Under 18 degrees, the heating goes to 20": its builder writes them in the Studio's chat.
struct rule {
  char *json, *id, *can, *tells;  // the rule as it came; tells: it runs when your code tells this ("": when it turns true)
  int met, ran;                   // met: its conditions are true, and it has run for that
  uint64_t ran_at;
};
struct note {
  struct note *next;
  char *words;
};

// A connection, sealed (https) or not.
struct seal;
struct wire {
  connection at;        // NOBODY: there is none
  struct seal *seal;    // NULL: it isn't sealed
  const char *why_not;  // why it couldn't be opened, when that is known
};
// A WebSocket on one, and what came on it: `message` is whole when read_message says so.
struct ws {
  struct wire wire;
  unsigned char *in;
  size_t in_length, in_room;
  text message;
  int binary;
};

// Sound that waits, the oldest first.
struct sound {
  int16_t *data;
  size_t room, from, count;
};
// A talk by its own microphone and loudspeaker. All but its WebSocket is under the lock.
struct talk {
  int on, over, pressed, ready, held;  // on: from the moment somebody wants it, until nothing of it is left
  int listens;                         // your function listens at this moment
  char id[37], *at, *why;              // at: where its sound goes. why: there is no talk
  struct sound heard, said;
  size_t notes;                        // how much of `said`, at its front, is no voice: its two notes
  uint32_t newest, stopped;            // sentences, by number: the newest that came, the last its button stopped
  uint64_t until, voice;               // its loudspeaker has sound until then; its voice is heard until then
  struct ws ws;
  uint64_t its_thread, ears_thread, mouth_thread;
  thread ears, mouth;
};

struct Chrysty {
  // What you said, before it starts.
  char *about, *program, *code, *line_given;
  const char *language;
  struct can cans[CANS];
  struct tell tells[TELLS];
  struct told *stops, *shows;
  int can_count, tell_count, stop_count, show_count, silent;
  void (*log)(const char *, void *);
  void *log_data;
  void (*eyes)(ChrystyCall *, void *);
  void *eyes_data;
  size_t (*listen)(int16_t *, size_t, void *);  // NULL: the microphone of this computer
  void (*play)(const int16_t *, size_t, void *);
  void (*face)(const char *, const char *, void *);
  void *listen_data, *play_data, *face_data;
  int screen_wide, screen_high;
  void (*draw)(const uint16_t *, int, int, void *);  // rows of its screen, with its face on them
  void *draw_data;
  int hears, speaks, interrupts, talks;  // talks: it could, when it started
  char *microphone, *speaker, *camera;  // which of this computer's, when CHRYSTY_MICROPHONE and the others say so
  char *mistake;

  // Between the threads, under the lock.
  mutex lock;
  condition wake;
  struct read reads[READS];
  int read_count;
  struct note *outbox, *events, *kept;
  int event_count;
  struct ChrystyCall *queue, *running, *looks;  // looks: the photos asked for
  text photo;                                   // the newest, ready to go
  struct rule rules[RULES];
  int rule_count;
  const char *name, *why;
  int started, closing, over, welcomed, unclaimed, moving, look_all;
  int waiting;  // how many threads wait for its end
  uint64_t line_thread, work_thread, look_thread, draw_thread;
  thread line, work, look, talking, drawing;
  struct talk talk;
  int does, feels, shown_does, shown_feels;
  uint64_t since;  // it does that since then
  void (*wires)(const char *, void *);  // the ready-made program: what is wired to it, as its maker said it in the chat
  void *wires_data;
  char *look_is;   // how its face looks, as its maker designed it; NULL: the first one
  int look_new;
  float loudness;  // of what it says now
  uint64_t loud_at;
  // Its key, and where it opens. `claim`: the code for whoever owns it, on one that people buy. `next`: the key its line
  // has just given it, until it was taken once.
  char *key, *key_line, *claim, *next;

  // The line's thread alone. `typed`: the code somebody typed in the terminal. `mark`: what the code is known by that
  // its key came with.
  struct ws line_ws;
  char *trouble, *typed, mark[21];
  int with_next, shown;  // shown: 1, its code; 2, that somebody has it
  int interruptible, wait, keys;  // keys: somebody sits at the terminal, and Enter is its button
  uint64_t stop_by;  // while the line is open and it moves: when its two seconds without news are over
  double tokens;
  uint64_t tokens_at;
};

static void lock(Chrysty *p) { lock_it(&p->lock); }
static void unlock(Chrysty *p) { unlock_it(&p->lock); }

static void say(Chrysty *p, const char *format, ...) {
  char words[512];
  va_list given;
  if (p->silent) return;
  va_start(given, format);
  vsnprintf(words, sizeof words, format, given);
  va_end(given);
  if (p->log) p->log(words, p->log_data);
  else {
    printf("chrysty: %s\n", words);
    fflush(stdout);
  }
}

// Words that stay as long as the product: what chrysty_name and chrysty_why gave is never taken back.
static const char *keep(Chrysty *p, char *words) {
  struct note *note = (struct note *)need(malloc(sizeof *note));
  note->words = words;
  note->next = p->kept;
  p->kept = note;
  return words;
}

static void leave(struct note **list, char *words) {
  struct note *note = (struct note *)need(malloc(sizeof *note));
  note->words = words;
  note->next = NULL;
  while (*list) list = &(*list)->next;
  *list = note;
}
static char *take(struct note **list) {
  struct note *note = *list;
  char *words = note->words;
  *list = note->next;
  free(note);
  return words;
}

static volatile sig_atomic_t interrupted;
#if !defined(ESP_PLATFORM)
static void interrupt(int number) {
  interrupted = 1;
  signal(number, SIG_DFL);  // pressed again: it ends at once
}
#endif

static int leaving(Chrysty *p) {
  int closing;
  lock(p);
  if (p->interruptible && interrupted && this_thread() == p->line_thread) p->closing = 1;
  closing = p->closing;
  unlock(p);
  return closing;
}

// --- What you write, before it starts ---

static void wrong(Chrysty *p, const char *format, ...) {
  char words[300];
  va_list given;
  va_start(given, format);
  vsnprintf(words, sizeof words, format, given);
  va_end(given);
  if (!p->mistake) p->mistake = copy(words, 300);  // the first one is told when it starts
}

static int right_name(const char *name, size_t most) {
  size_t i;
  if (!name || *name < 'a' || *name > 'z') return 0;
  for (i = 0; name[i]; i++)
    if (!((name[i] >= 'a' && name[i] <= 'z') || (name[i] >= '0' && name[i] <= '9') || name[i] == '_')) return 0;
  return i <= most;
}
#define NAME_RULE "use small letters, digits and _, starting with a letter"

Chrysty *chrysty_product(const char *about) {
  Chrysty *p = (Chrysty *)need(calloc(1, sizeof *p));
  p->about = copy(about, 200);
  p->language = "c";
  p->name = p->why = "";
  p->over = 1;
  p->line_ws.wire.at = p->talk.ws.wire.at = NOBODY;
  make_locks(&p->lock, &p->wake);
  return p;
}

static struct can *find_can(Chrysty *p, const char *name) {
  int i;
  for (i = 0; name && i < p->can_count; i++)
    if (!strcmp(p->cans[i].name, name)) return &p->cans[i];
  return NULL;
}

// "espresso | latte|hot_water": the next one of them.
static const char *next_of(const char **some, size_t *length) {
  const char *one = *some, *end;
  if (!one) return NULL;
  end = one + strcspn(one, "|");
  *some = *end ? end + 1 : NULL;
  while (*one == ' ') one++;
  while (end > one && end[-1] == ' ') end--;
  *length = (size_t)(end - one);
  return one;
}
static void put_list(text *to, const char *some) {
  const char *one, *between = "";
  size_t length;
  while ((one = next_of(&some, &length))) put(to, between), put_bytes(to, one, length), between = ", ";
}
static char lower(char c) { return c >= 'A' && c <= 'Z' ? (char)(c + 32) : c; }
static int is_letter(char c) { return (lower(c) >= 'a' && lower(c) <= 'z') || (unsigned char)c >= 0x80; }
// "Hot-water" and "hot water" are "hot_water"; "-30" is never "30".
static char *bare(const char *words, size_t length) {
  text to = NEW;
  size_t i;
  put(&to, "");
  for (i = 0; i < length; i++) {
    const char c = lower(words[i]);
    if (c == ' ' || c == '_' || (c == '-' && i && is_letter(words[i - 1]) && i + 1 < length && is_letter(words[i + 1]))) {
      if (to.length && to.data[to.length - 1] != '_') put(&to, "_");
    } else put_bytes(&to, &c, 1);
  }
  return to.data;
}

static void forget_can(struct can *can) {
  int i;
  for (i = 0; i < ARGS; i++) free(can->one_of[i]);
  free(can->about);
}

void chrysty_can(Chrysty *p, const char *name, const char *about, const char *args, void (*run)(ChrystyCall *, void *), void *data) {
  struct can *can = find_can(p, name);
  const char *at = args ? args : "";
  if (!right_name(name, NAME)) { wrong(p, "can \"%s\": " NAME_RULE, name ? name : ""); return; }
  if (!run) { wrong(p, "can \"%s\": give it a function", name); return; }
  if (!can && p->can_count >= CANS) { wrong(p, "at most %d things it can do", CANS); return; }
  if (!can) can = &p->cans[p->can_count++];
  forget_can(can);
  memset(can, 0, sizeof *can);
  strcpy(can->name, name);
  can->risky = -1;
  can->moves = 1;
  can->run = run;
  can->data = data;
  can->about = copy(about, CAN_ABOUT);
  // "room:text, speed:number?", "drink:espresso|latte" or "room"
  for (;;) {
    static const char *const kinds[][2] = {{"", "any"}, {"any", "any"}, {"text", "text"}, {"number", "number"}, {"yes/no", "bool"},
                                           {"?", "any?"}, {"any?", "any?"}, {"text?", "text?"}, {"number?", "number?"}, {"yes/no?", "bool?"}};
    char part[2][NAME + 10] = {"", ""};
    const char *kind = "", *one, *some;
    size_t length = 0, i;
    int half = 0;
    while (*at == ' ' || *at == ',') at++;
    if (!*at) break;
    for (; *at && *at != ','; at++) {
      if (*at == ' ') continue;
      if (!half && (*at == ':' || *at == '?')) {
        half = 1, length = 0;
        kind = at + 1;
        if (*at == ':') continue;
      }
      if (length < sizeof part[0] - 1) part[half][length++] = *at;
    }
    if (!right_name(part[0], NAME)) wrong(p, "can \"%s\", value \"%s\": " NAME_RULE, name, part[0]);
    if (can->count >= ARGS) wrong(p, "can \"%s\": at most %d values", name, ARGS);
    if (p->mistake) break;
    strcpy(can->args[can->count], part[0]);
    if (*kind && kind < at && memchr(kind, '|', (size_t)(at - kind))) {
      text list = NEW;
      const char *end = at;
      int many = 0, right = 1;
      while (end[-1] == ' ') end--;
      can->kinds[can->count] = end[-1] == '?' ? "text?" : "text";
      put_bytes(&list, kind, (size_t)(end - kind) - (end[-1] == '?'));
      some = can->one_of[can->count] = list.data;
      while ((one = next_of(&some, &length))) many++, right = right && length && length <= VALUE_TEXT;
      if (!right || many > VALUES) {
        wrong(p, "can \"%s\", %s: 1 to %d values, each at most %d characters", name, part[0], VALUES, VALUE_TEXT);
        break;
      }
    }
    for (i = 0; i < sizeof kinds / sizeof *kinds; i++)
      if (!strcmp(part[1], kinds[i][0])) can->kinds[can->count] = kinds[i][1];
    if (!can->kinds[can->count]) {
      wrong(p, "can \"%s\": \"%s\" is not a kind of value: text, number, yes/no or any (with ? when it can be left out)", name, part[1]);
      break;
    }
    can->count++;
  }
}

static struct can *said_can(Chrysty *p, const char *name) {
  struct can *can = find_can(p, name);
  if (!can) wrong(p, "\"%s\" is not something it can do: say chrysty_can first", name ? name : "");
  return can;
}
void chrysty_risky(Chrysty *p, const char *name, int risky) {
  struct can *can = said_can(p, name);
  if (can) can->risky = risky != 0;
}
void chrysty_moves(Chrysty *p, const char *name, int moves) {
  struct can *can = said_can(p, name);
  if (can) can->moves = moves != 0;
}
void chrysty_limit(Chrysty *p, const char *name, int seconds) {
  struct can *can = said_can(p, name);
  if (can) can->seconds = seconds < 1 ? 1 : seconds > CAN_SECONDS ? CAN_SECONDS : seconds;
}

// Under the lock, once it runs.
static struct read *find_read(Chrysty *p, const char *name, int make) {
  int i;
  for (i = 0; i < p->read_count; i++)
    if (!strcmp(p->reads[i].name, name)) return &p->reads[i];
  if (!make || p->read_count >= READS) return NULL;
  strcpy(p->reads[p->read_count].name, name);
  return &p->reads[p->read_count++];
}
static struct read *add_read(Chrysty *p, const char *name, const char *about, void *data) {
  struct read *read;
  if (!right_name(name, READ_NAME)) { wrong(p, "reads \"%s\": " NAME_RULE, name ? name : ""); return NULL; }
  if (!(read = find_read(p, name, 1))) { wrong(p, "at most %d things it reads", READS); return NULL; }
  free(read->about);
  read->about = copy(about, READ_ABOUT);
  read->number = NULL;
  read->words = NULL;
  read->yes_no = NULL;
  read->data = data;
  read->every = 2000;
  return read;
}
void chrysty_reads(Chrysty *p, const char *name, const char *about, double (*look)(void *), void *data) {
  struct read *read = add_read(p, name, about, data);
  if (read) read->number = look;
}
void chrysty_reads_text(Chrysty *p, const char *name, const char *about, const char *(*look)(void *), void *data) {
  struct read *read = add_read(p, name, about, data);
  if (read) read->words = look;
}
void chrysty_reads_yes_no(Chrysty *p, const char *name, const char *about, int (*look)(void *), void *data) {
  struct read *read = add_read(p, name, about, data);
  if (read) read->yes_no = look;
}
void chrysty_every(Chrysty *p, const char *name, double seconds) {
  struct read *read = name ? find_read(p, name, 0) : NULL;
  if (read) read->every = (uint64_t)((seconds < 0.2 ? 0.2 : seconds > 86400 ? 86400 : seconds) * 1000);
}

void chrysty_tells(Chrysty *p, const char *name, const char *about) {
  int i;
  if (!right_name(name, READ_NAME)) { wrong(p, "tells \"%s\": " NAME_RULE, name ? name : ""); return; }
  for (i = 0; i < p->tell_count && strcmp(p->tells[i].name, name); i++) {}
  if (i == TELLS) { wrong(p, "at most %d things it tells", TELLS); return; }
  if (i == p->tell_count) strcpy(p->tells[p->tell_count++].name, name);
  free(p->tells[i].about);
  p->tells[i].about = copy(about, READ_ABOUT);
}

static void one_more(struct told **list, int *count, void (*run)(const char *, void *), void *data) {
  *list = (struct told *)need(realloc(*list, sizeof **list * (size_t)(*count + 1)));
  (*list)[*count].run = run;
  (*list)[(*count)++].data = data;
}
void chrysty_on_stop(Chrysty *p, void (*stop)(const char *, void *), void *data) { one_more(&p->stops, &p->stop_count, stop, data); }
void chrysty_on_unclaimed(Chrysty *p, void (*show)(const char *, void *), void *data) { one_more(&p->shows, &p->show_count, show, data); }
#if !defined(ESP_PLATFORM)
static char *setting(const char *name);
static void own_photo(ChrystyCall *call);
#endif
// Whether it has this part. CHRYSTY_MICROPHONE, CHRYSTY_SPEAKER and CHRYSTY_CAMERA come before what your code says: "off",
// or which one of this computer's (`which`).
static int has(const char *name, char **which) {
  free(*which);
  *which = NULL;
#if defined(ESP_PLATFORM)
  (void)name;
#else
  *which = setting(name);
#endif
  return !*which || strcmp(*which, "off");
}

// A photo is taken by the looks' thread, beside what runs: "what do you see?" is answered while it drives.
static void snap(ChrystyCall *call, void *data) {
  Chrysty *p = call->product;
  (void)data;
#if !defined(ESP_PLATFORM)
  if (!p->eyes || p->camera) own_photo(call);
  else
#endif
  p->eyes(call, p->eyes_data);
  if (!call->answer && !call->failed) chrysty_failed(call, "it sees nothing: its camera gave no photo");
}
void chrysty_sees(Chrysty *p, void (*look)(ChrystyCall *, void *), void *data) {
#if defined(ESP_PLATFORM)
  if (!look) { wrong(p, "sees: a chip has no camera of its own. Give it a function that takes a photo with yours"); return; }
#endif
  if (!has("CHRYSTY_CAMERA", &p->camera)) return;
  p->eyes = look, p->eyes_data = data;
  chrysty_can(p, "snap", "Take a photo of what it sees now", NULL, snap, NULL);
  chrysty_risky(p, "snap", 0);
  chrysty_moves(p, "snap", 0);
}
void chrysty_hears(Chrysty *p, size_t (*listen)(int16_t *, size_t, void *), void *data) {
#if defined(ESP_PLATFORM)
  if (!listen) { wrong(p, "hears: a chip has no microphone of its own. Give it a function that reads yours"); return; }
#endif
  p->hears = has("CHRYSTY_MICROPHONE", &p->microphone);
  p->listen = p->microphone ? NULL : listen, p->listen_data = data;
}
void chrysty_speaks(Chrysty *p, void (*play)(const int16_t *, size_t, void *), void *data) {
#if defined(ESP_PLATFORM)
  if (!play) { wrong(p, "speaks: a chip has no loudspeaker of its own. Give it a function that plays with yours"); return; }
#endif
  p->speaks = has("CHRYSTY_SPEAKER", &p->speaker);
  p->play = p->speaker ? NULL : play, p->play_data = data;
}
void chrysty_interrupt(Chrysty *p, int may) { p->interrupts = may != 0; }
void chrysty_face(Chrysty *p, void (*show)(const char *, const char *, void *), void *data) { p->face = show, p->face_data = data; }
void chrysty_screen(Chrysty *p, int wide, int high, void (*draw)(const uint16_t *, int, int, void *), void *data) {
  if (wide < 1 || high < 1 || wide > 4096 || high > 4096 || !draw) wrong(p, "chrysty_screen: the size of its screen in dots, and a function that shows them");
  else p->screen_wide = wide, p->screen_high = high, p->draw = draw, p->draw_data = data;
}
static void set(char **to, const char *words) {
  free(*to);
  *to = words && *words ? copy(words, 1000) : NULL;
}
void chrysty_code(Chrysty *p, const char *code, const char *line) { set(&p->code, code), set(&p->line_given, line); }
void chrysty_program(Chrysty *p, const char *name) { set(&p->program, name); }
void chrysty_language(Chrysty *p, const char *language) { p->language = language; }
void chrysty_on_wires(Chrysty *p, void (*learn)(const char *, void *), void *data) { p->wires = learn, p->wires_data = data; }
void chrysty_log(Chrysty *p, void (*log)(const char *, void *), void *data) { p->log = log, p->log_data = data, p->silent = !log; }
void chrysty_say(Chrysty *p, const char *words) { say(p, "%s", words); }

// --- Inside your function ---

static struct given *find_given(ChrystyCall *call, const char *arg) {
  int i;
  for (i = 0; arg && i < call->can->count; i++)
    if (!strcmp(call->can->args[i], arg) && call->given[i].kind != NOTHING) return &call->given[i];
  return NULL;
}
int chrysty_given(ChrystyCall *call, const char *arg) { return find_given(call, arg) != NULL; }
const char *chrysty_text(ChrystyCall *call, const char *arg) {
  struct given *given = find_given(call, arg);
  return given ? given->text : "";
}
double chrysty_number(ChrystyCall *call, const char *arg, double otherwise) {
  struct given *given = find_given(call, arg);
  return !given ? otherwise : given->kind == TEXT ? number_of(given->text, otherwise) : given->number;
}
int chrysty_yes_no(ChrystyCall *call, const char *arg, int otherwise) {
  struct given *given = find_given(call, arg);
  if (!given) return otherwise;
  if (given->kind != TEXT) return given->number != 0;
  return !strcmp(given->text, "true") ? 1 : !strcmp(given->text, "false") ? 0 : otherwise;
}
int chrysty_stopping(ChrystyCall *call) {
  int stopping;
  lock(call->product);
  stopping = call->stopping;
  unlock(call->product);
  return stopping;
}
static void answer(ChrystyCall *call, const char *words, size_t most, int failed) {
  free(call->answer);
  call->answer = words ? copy(words, most) : NULL;
  call->failed = failed;
}
void chrysty_answer(ChrystyCall *call, const char *words) { answer(call, words, READ_TEXT, 0); }
void chrysty_failed(ChrystyCall *call, const char *why) { answer(call, why && *why ? why : "it didn't work", 200, 1); }

// The photo as the line takes it: how long its header is, the header, then the photo itself. It goes before the answer.
void chrysty_photo(ChrystyCall *call, const void *bytes, size_t length) {
  const unsigned char *in = (const unsigned char *)bytes;
  const char *type = !in || length < 12 ? NULL : in[0] == 0xFF && in[1] == 0xD8 ? "image/jpeg" : !memcmp(in + 1, "PNG", 3) ? "image/png"
                     : !memcmp(in, "RIFF", 4) && !memcmp(in + 8, "WEBP", 4) ? "image/webp" : NULL;
  char header[50], size[4] = {0, 0, 0, 0}, why[120];
  text frame = NEW;
  if (!in || !length) return;
  if (!type) { chrysty_failed(call, "it sees nothing: this is no JPEG, PNG or WebP"); return; }
  if (length > PHOTO_MOST) {
    snprintf(why, sizeof why, "its photo is too big (%d KB, at most %d): make it smaller, 1024 pixels wide is plenty", (int)((length + 1023) / 1024), PHOTO_MOST / 1024);
    chrysty_failed(call, why);
    return;
  }
  size[3] = (char)snprintf(header, sizeof header, "{\"t\":\"photo\",\"type\":\"%s\"}", type);
  put_bytes(&frame, size, 4), put(&frame, header), put_bytes(&frame, in, length);
  lock(call->product);
  free(call->product->photo.data);
  call->product->photo = frame;
  unlock(call->product);
  chrysty_answer(call, "sent");
}

static void forget_call(ChrystyCall *call) {
  int i;
  for (i = 0; i < ARGS; i++) free(call->given[i].text);
  free(call->id);
  free(call->answer);
  free(call);
}

// A value that is one of a few becomes exactly that one; when it is none of them, your function isn't called.
static int right_values(ChrystyCall *call) {
  int i;
  for (i = 0; i < call->can->count; i++) {
    struct given *given = &call->given[i];
    const char *some = call->can->one_of[i], *one;
    char *meant, *found = NULL;
    size_t length;
    int same = 0;
    if (!some || given->kind == NOTHING) continue;
    meant = bare(given->text, strlen(given->text));
    while (same >= 0 && (one = next_of(&some, &length))) {
      char *it = bare(one, length);
      const int exact = strlen(given->text) == length && !memcmp(given->text, one, length);
      if (exact || !strcmp(it, meant)) {
        text its = NEW;
        put_bytes(&its, one, length);
        free(found);
        found = its.data;
        same = exact ? -1 : same + 1;
      }
      free(it);
    }
    free(meant);
    if (same == 1 || same == -1) {
      free(given->text);
      given->text = found;
      given->kind = TEXT;
    } else {
      text why = NEW;
      put(&why, call->can->args[i]), put(&why, ": one of "), put_list(&why, call->can->one_of[i]);
      chrysty_failed(call, why.data);
      free(why.data), free(found);
      return 0;
    }
  }
  return 1;
}

// --- What it does: the work's thread runs your functions, one at a time, in the order asked ---

// Under the lock. What waits for the line when it is away: the newest.
static void leave_news(Chrysty *p, char *words) {
  leave(&p->events, words);
  if (++p->event_count > EVENTS_KEPT) free(take(&p->events)), p->event_count--;
}

// Under the lock. How it ended, for whoever asked; what a rule did is told like news.
static void leave_done(Chrysty *p, const char *id, int rule, int ok, const char *words) {
  text done = NEW;
  put(&done, rule ? "{\"t\":\"ruled\",\"id\":" : "{\"t\":\"done\",\"id\":");
  put_quoted(&done, id);
  put(&done, ok ? ",\"ok\":true" : ",\"ok\":false");
  if (!ok || !rule) {
    put(&done, ok ? ",\"v\":" : ",\"err\":");
    if (words) put_quoted(&done, words);
    else put(&done, "null");
  }
  put(&done, "}");
  if (rule) leave_news(p, done.data);
  else leave(&p->outbox, done.data);
}

// What was asked, with its values: NULL when it can't do that. `args`: JSON.
static ChrystyCall *new_call(Chrysty *p, struct can *can, const char *id, const char *args, double seconds) {
  ChrystyCall *call = (ChrystyCall *)need(calloc(1, sizeof *call));
  int i;
  call->product = p;
  call->can = can;
  call->id = copy(id, 40);
  if (seconds <= 0) seconds = can->seconds ? can->seconds : 30;
  call->limit = (uint64_t)((seconds > CAN_SECONDS ? CAN_SECONDS : seconds) * 1000);
  for (i = 0; i < can->count; i++) {
    const char *value = member(args, can->args[i]), *end = value ? after(value, 0) : NULL;
    struct given *given = &call->given[i];
    if (!end || *value == 'n') continue;
    if (*value == '"') given->kind = TEXT, given->text = words_of(value, 4000);
    else {
      text same = NEW;
      put_bytes(&same, value, (size_t)(end - value));
      given->text = same.data;
      given->kind = *value == 't' || *value == 'f' ? YES_NO : *value == '{' || *value == '[' ? TEXT : NUMBER;
      given->number = given->kind == YES_NO ? *value == 't' : number_at(value, 0);
    }
  }
  return call;
}
static void sense(ChrystyCall *call, void *data);
// Under the lock. It waits for its turn; 0 when too many do.
static int put_in_line(Chrysty *p, ChrystyCall *call) {
  ChrystyCall **last;
  int waiting = 0;
  for (last = call->can->run == snap || call->can->run == sense ? &p->looks : &p->queue; *last; last = &(*last)->next) waiting++;
  if (waiting >= WAITING) return 0;
  *last = call;
  wake(&p->wake);
  return 1;
}

THREAD(work) {
  Chrysty *p = (Chrysty *)given;
  lock(p);
  p->work_thread = this_thread();
  for (;;) {
    ChrystyCall *call;
    while (!p->queue && !p->closing) wait_wake(&p->wake, &p->lock);
    if (p->closing) break;
    call = p->queue;
    p->queue = call->next;
    p->running = call;
    call->until = now_ms() + call->limit;
    unlock(p);
    if (call->rule) say(p, "by itself: %s", call->id);
    if (right_values(call)) call->can->run(call, call->can->data);
    fflush(stdout);  // what it printed is seen now, in a service's log too
    lock(p);
    p->running = NULL;
    if (call->stopping && !call->answered) leave_done(p, call->id, call->rule, 0, "stopped");
    else if (!call->answered) leave_done(p, call->id, call->rule, !call->failed, call->answer);
    forget_call(call);
  }
  unlock(p);
  THREAD_END;
}

// It moves now, so it is stopped when the line goes quiet.
static int armed(Chrysty *p) {
  int moving;
  lock(p);
  moving = p->moving || (p->running && p->running->can->moves && !p->running->stopping);
  unlock(p);
  return moving;
}

static void stop_now(Chrysty *p, const char *why) {
  int i;
  lock(p);
  p->moving = 0;
  if (p->running) p->running->stopping = 1;
  while (p->queue) {
    ChrystyCall *call = p->queue;
    p->queue = call->next;
    leave_done(p, call->id, call->rule, 0, "stopped");
    forget_call(call);
  }
  unlock(p);
  for (i = 0; i < p->stop_count; i++) p->stops[i].run(why, p->stops[i].data);
}

static void stop_what_takes_too_long(Chrysty *p) {
  struct can *can = NULL;
  int seconds = 0;
  lock(p);
  if (p->running && !p->running->answered && !p->running->stopping && now_ms() > p->running->until) {
    can = p->running->can;
    seconds = (int)(p->running->limit / 1000);
    p->running->answered = p->running->stopping = 1;
    leave_done(p, p->running->id, p->running->rule, 0, "timeout");
  }
  unlock(p);
  if (!can) return;
  say(p, "%s took more than %d s. When it needs longer: %s", can->name, seconds, strcmp(p->language, "c") ? ".limit(120), after its can" : "chrysty_limit(robot, name, 120)");
  if (can->moves) stop_now(p, "limit");
}

// --- What it does by itself: its rules, with the line or without it (the looks' thread) ---

static void forget_rule(struct rule *rule) { free(rule->json), free(rule->id), free(rule->can), free(rule->tells); }

// Its rules, from the line's message, or from the file they are kept in. What this kit can't read, it leaves.
static void learn_rules(Chrysty *p, const char *message) {
  struct rule before[RULES];
  const char *one = message && after(message, 0) ? next_one(member(message, "rules"), 1) : NULL, *end;
  const char *look = one || (message && after(message, 0)) ? member(message, "look") : NULL;
  int known, i;
  lock(p);
  if (look && *look == '{' && (end = after(look, 0)) != NULL && (!p->look_is || strncmp(p->look_is, look, (size_t)(end - look)) || p->look_is[end - look])) {
    text same = NEW;
    put_bytes(&same, look, (size_t)(end - look));
    free(p->look_is);
    p->look_is = same.data, p->look_new = 1;
  }
  known = p->rule_count;
  memcpy(before, p->rules, sizeof before);
  p->rule_count = 0;
  for (; one && p->rule_count < RULES; one = next_one(end, 0)) {
    struct rule rule = {NULL, NULL, NULL, NULL, 0, 0, 0};
    text same = NEW;
    if (!(end = after(one, 0))) break;
    put_bytes(&same, one, (size_t)(end - one));
    rule.json = same.data;
    // One that didn't change goes on where it was.
    for (i = 0; i < known; i++)
      if (before[i].json && !strcmp(before[i].json, rule.json)) rule.met = before[i].met, rule.ran = before[i].ran, rule.ran_at = before[i].ran_at;
    rule.id = words_of(member(one, "id"), READ_NAME), rule.can = words_of(member(one, "can"), NAME), rule.tells = words_of(member(one, "tells"), READ_NAME);
    if (*rule.id && *rule.can && (*rule.tells || next_one(member(one, "when"), 1))) p->rules[p->rule_count++] = rule;
    else forget_rule(&rule);
  }
  unlock(p);
  for (i = 0; i < known; i++) forget_rule(&before[i]);
}

static int same_words(const char *one, const char *other) {
  while (*one && lower(*one) == lower(*other)) one++, other++;
  return !*one && !*other;
}
static int true_now(const struct read *read, const char *is, const char *value) {
  text raw = NEW;
  char *words;
  const char *end = value ? after(value, 0) : NULL;
  double number;
  int same, answer;
  if (!read || !read->known || read->kind == NOTHING || !end) return 0;
  if (*value == '"') words = words_of(value, 4000);
  else put_bytes(&raw, value, (size_t)(end - value)), words = raw.data;
  number = number_of(words, NAN);  // nothing is above it, below it, or the same
  same = read->kind == NUMBER ? read->value == number : same_words(read->kind == TEXT ? read->text : read->value != 0 ? "true" : "false", words);
  if (!strcmp(is, "below")) answer = read->kind == NUMBER && read->value < number;
  else if (!strcmp(is, "above")) answer = read->kind == NUMBER && read->value > number;
  else answer = !strcmp(is, "equal") ? same : !strcmp(is, "not_equal") && !same;
  free(words);
  return answer;
}
// Under the lock. Are all its conditions true now? A reading nobody knows yet makes none true.
static int holds(Chrysty *p, const struct rule *rule) {
  const char *one;
  for (one = next_one(member(rule->json, "when"), 1); one; one = next_one(after(one, 0), 0)) {
    char *name = words_of(member(one, "reading"), READ_NAME), *is = words_of(member(one, "is"), 20);
    int yes = true_now(find_read(p, name, 0), is, member(one, "value"));
    free(name), free(is);
    if (!yes) return 0;
  }
  return 1;
}
// Under the lock. Does what this rule began the last time still wait, or go on?
static int still_at(Chrysty *p, const struct rule *rule) {
  const ChrystyCall *one = p->running;
  if (one && one->rule && !strcmp(one->id, rule->id)) return 1;
  for (one = p->queue; one; one = one->next)
    if (one->rule && !strcmp(one->id, rule->id)) return 1;
  return 0;
}
// Under the lock. Does what a rule says, in its turn, as if someone had asked. 0: not now, it is looked at again soon.
static int carry(Chrysty *p, struct rule *rule) {
  struct can *can = find_can(p, rule->can);
  ChrystyCall *call;
  // Not in this program; or something a person must say yes to, each time: never by itself.
  if (!can || can->risky > 0) return 1;
  // What moves needs the line: without it, nobody could stop it.
  if (can->moves && !p->welcomed) return 0;
  // A value that goes up and down around its limit starts it not so often. What your code tells (a button that is pressed)
  // starts it each time, only never while its last time isn't over.
  if (*rule->tells && still_at(p, rule)) return 0;
  if (rule->ran && now_ms() - rule->ran_at < (*rule->tells ? TOLD_REST_MS : RULE_REST_MS)) return 0;
  call = new_call(p, can, rule->id, member(rule->json, "args"), 0);
  call->rule = 1;
  if (!put_in_line(p, call)) {
    forget_call(call);
    return 0;
  }
  rule->ran = 1;
  rule->ran_at = now_ms();
  return 1;
}
// A rule runs when its conditions turn true, once, and again after they were false; or, while they are true, each time
// your code tells what it waits for (`told`).
static void follow(Chrysty *p, const char *told) {
  int i;
  lock(p);
  for (i = 0; i < p->rule_count; i++) {
    struct rule *rule = &p->rules[i];
    if (told || *rule->tells) {
      if (told && !strcmp(told, rule->tells) && holds(p, rule)) carry(p, rule);
    } else rule->met = holds(p, rule) && (rule->met || carry(p, rule));
  }
  unlock(p);
}

// --- What it reads: the looks' thread ---

// Under the lock.
static void learn(struct read *read, int kind, double value, const char *words) {
  char *words_now = kind == TEXT ? copy(words, READ_TEXT) : NULL;
  if (read->known && read->kind == kind && (kind == NOTHING || (kind == TEXT ? !strcmp(read->text, words_now) : read->value == value))) {
    free(words_now);
    return;
  }
  free(read->text);
  read->text = words_now;
  read->kind = kind;
  read->value = value;
  read->known = read->unsent = 1;
}

THREAD(look) {
  Chrysty *p = (Chrysty *)given;
  lock(p);
  p->look_thread = this_thread();
  unlock(p);
  while (!leaving(p)) {
    int i, count, all;
    lock(p);
    count = p->welcomed || p->rule_count ? p->read_count : 0;
    all = p->look_all;
    p->look_all = 0;
    while (p->looks) {
      ChrystyCall *call = p->looks;
      p->looks = call->next;
      unlock(p);
      call->can->run(call, call->can->data);
      fflush(stdout);
      lock(p);
      leave_done(p, call->id, call->rule, !call->failed, call->answer);
      forget_call(call);
    }
    if (p->face && (p->does != p->shown_does || p->feels != p->shown_feels)) {
      const int does = p->shown_does = p->does, feels = p->shown_feels = p->feels;
      unlock(p);
      p->face(DOES[does], FEELS[feels], p->face_data);
      lock(p);
    }
    unlock(p);
    for (i = 0; i < count && !leaving(p); i++) {
      struct read *read = &p->reads[i];
      const char *words = NULL;
      double value = 0;
      int kind = NOTHING;
      if ((!read->number && !read->words && !read->yes_no) || (!all && read->looked && now_ms() - read->looked_at < read->every)) continue;
      read->looked = 1;
      read->looked_at = now_ms();
      if (read->number) {
        value = read->number(read->data);
        if (value - value == 0) kind = NUMBER;
      } else if (read->yes_no) {
        value = read->yes_no(read->data);
        if (value >= 0) kind = YES_NO;
      } else if ((words = read->words(read->data)) != NULL) kind = TEXT;
      lock(p);
      learn(read, kind, value, words);
      unlock(p);
    }
    follow(p, NULL);
    pause_ms(25);
  }
  THREAD_END;
}

static void now_is(Chrysty *p, const char *name, int kind, double value, const char *words) {
  struct read *read;
  if (!right_name(name, READ_NAME)) { say(p, "\"%s\": " NAME_RULE, name ? name : ""); return; }
  lock(p);
  if ((read = find_read(p, name, 1)) != NULL) learn(read, kind, value, words);
  unlock(p);
  if (!read) say(p, "\"%s\": at most %d things it reads", name, READS);
}
void chrysty_now(Chrysty *p, const char *name, double value) { now_is(p, name, value - value == 0 ? NUMBER : NOTHING, value, NULL); }
void chrysty_now_text(Chrysty *p, const char *name, const char *value) { now_is(p, name, value ? TEXT : NOTHING, 0, value); }
void chrysty_now_yes_no(Chrysty *p, const char *name, int value) { now_is(p, name, YES_NO, value != 0, NULL); }

void chrysty_happened(Chrysty *p, const char *name, const char *details) {
  text event = NEW;
  char *more = details ? copy(details, DETAILS + 1) : NULL;
  const char *end = more && *spaces(more) == '{' ? after(more, 0) : NULL;
  if (!right_name(name, READ_NAME)) { say(p, "\"%s\": " NAME_RULE, name ? name : ""); free(more); return; }
  if (more && (!end || *spaces(end) || strlen(more) > DETAILS)) {
    say(p, "\"%s\": its details are left out: at most %d bytes of JSON, like {\"where\": \"hallway\"}", name, DETAILS);
    end = NULL;
  }
  put(&event, "{\"t\":\"e\",\"n\":");
  put_quoted(&event, name);
  put(&event, ",\"d\":");
  put(&event, end ? more : "{}");
  put(&event, "}");
  free(more);
  lock(p);
  if (p->unclaimed) free(event.data);  // nobody has it: there is nobody to tell
  else leave_news(p, event.data);
  unlock(p);
  follow(p, name);
}

void chrysty_moving(Chrysty *p, int on) {
  lock(p);
  p->moving = on != 0;
  unlock(p);
}
const char *chrysty_why(Chrysty *p) {
  const char *why;
  lock(p);
  why = p->why;
  unlock(p);
  return why;
}
const char *chrysty_name(Chrysty *p) {
  const char *name;
  lock(p);
  name = p->name;
  unlock(p);
  return name;
}
int chrysty_connected(Chrysty *p) {
  int connected;
  lock(p);
  connected = p->welcomed;
  unlock(p);
  return connected;
}

// --- The connection (one thread alone, from here on: the one that opened it) ---

// What must go on while it waits for something: nothing that moves is left without a line, and nothing runs for ever.
static void watch(Chrysty *p) {
  if (this_thread() == p->talk.its_thread) return;  // a talk has a connection of its own, and watches nothing
  if (!chrysty_connected(p) && armed(p)) stop_now(p, "line_lost");
  stop_what_takes_too_long(p);
}
// Waits. Returns 0 when it is time to leave.
static int rest(Chrysty *p, int ms) {
  uint64_t end = now_ms() + (uint64_t)ms;
  while (!leaving(p) && now_ms() < end) {
    watch(p);
    pause_ms(20);
  }
  return !leaving(p);
}

static int ready(connection c, int to_write, int ms) {
#if defined(_WIN32) || defined(ESP_PLATFORM)
  fd_set some, bad;
  struct timeval most;
  most.tv_sec = ms / 1000;
  most.tv_usec = ms % 1000 * 1000;
  FD_ZERO(&some);
  FD_ZERO(&bad);
  FD_SET(c, &some);
  FD_SET(c, &bad);
  return select((int)c + 1, to_write ? NULL : &some, to_write ? &some : NULL, &bad, &most) != 0;
#else
  struct pollfd one;
  one.fd = c;
  one.events = to_write ? POLLOUT : POLLIN;
  one.revents = 0;
  return poll(&one, 1, ms) > 0;
#endif
}
// The same for longer, while everything else goes on.
static int ready_soon(Chrysty *p, connection c, int to_write, uint64_t until) {
  while (!ready(c, to_write, 20)) {
    if (leaving(p) || now_ms() >= until) return 0;
    watch(p);
  }
  return 1;
}

struct address {
  char host[256], port[8];
  int sealed;  // https
};
// "http://192.168.1.20:4748", "https://line.example.com". 0 when it isn't one it can speak to.
static int read_address(const char *given, struct address *to) {
  const char *at = given, *end;
  size_t length;
  to->sealed = !strncmp(at, "https://", 8) || !strncmp(at, "wss://", 6);
  if (!to->sealed && strncmp(at, "http://", 7) && strncmp(at, "ws://", 5)) return 0;
  at = strstr(at, "://") + 3;
  end = *at == '[' ? strchr(at++, ']') : at + strcspn(at, ":/");
  if (!end || !(length = (size_t)(end - at)) || length >= sizeof to->host) return 0;
  memcpy(to->host, at, length);
  to->host[length] = 0;
  if (*end == ']') end++;
  strcpy(to->port, to->sealed ? "443" : "80");
  if (*end == ':') {
    length = strspn(end + 1, "0123456789");
    if (!length || length > 5) return 0;
    memcpy(to->port, end + 1, length);
    to->port[length] = 0;
  }
  return 1;
}

// What seals an https line (TLS), by what each system has already. The same five in each:
//   seal_open   shakes hands, and checks that the other side is who it says. 0: it isn't, or it is no secure line
//   seal_get    what came, in the clear: how many bytes, 0 when there is nothing yet, -1 when it was closed
//   seal_put    sends: how many bytes it took, 0 when it can't now, -1 when it was closed
//   seal_rest   1 when nothing sealed waits to be sent any more, 0 when it can't be sent now, -1 when it was closed
//   seal_free
#define NOT_TRUSTED "its certificate is not one this computer trusts, or it is another address's"
#define NOT_SEALED "it gave no secure connection"

#if defined(ESP_PLATFORM)
struct seal {
  esp_tls_t *tls;
};
static int seal_got(ssize_t count) { return count > 0 ? (int)count : count == ESP_TLS_ERR_SSL_WANT_READ || count == ESP_TLS_ERR_SSL_WANT_WRITE ? 0 : -1; }
static int seal_get(struct wire *wire, char *to, int most) { return seal_got(esp_tls_conn_read(wire->seal->tls, to, (size_t)most)); }
static int seal_put(struct wire *wire, const char *data, int count) { return seal_got(esp_tls_conn_write(wire->seal->tls, data, (size_t)count)); }
static int seal_rest(struct wire *wire) { (void)wire; return 1; }
static void seal_free(struct wire *wire) {
  esp_tls_conn_destroy(wire->seal->tls);  // it closes the connection too
  wire->at = NOBODY;
  free(wire->seal);
}
// It opens the connection as well. A chip's clock may not be set yet, so a certificate's dates aren't looked at.
static int seal_reach(Chrysty *p, struct wire *wire, const struct address *where, uint64_t until) {
  esp_tls_cfg_t how;
  esp_tls_error_handle_t errors;
  int done = 0, code = 0, flags = 0;
  memset(&how, 0, sizeof how);
  how.crt_bundle_attach = esp_crt_bundle_attach;
  how.non_block = true;
  how.timeout_ms = ANSWER_MS;
  wire->seal = (struct seal *)need(calloc(1, sizeof *wire->seal));
  wire->seal->tls = (esp_tls_t *)need(esp_tls_init());
  while (!done && !leaving(p) && now_ms() < until) {
    if ((done = esp_tls_conn_new_async(where->host, (int)strlen(where->host), atoi(where->port), &how, wire->seal->tls)) == 0) pause_ms(10);
    watch(p);
  }
  if (done == 1 && esp_tls_get_conn_sockfd(wire->seal->tls, &wire->at) == ESP_OK) return 1;
  if (done < 0 && esp_tls_get_error_handle(wire->seal->tls, &errors) == ESP_OK) {
    esp_tls_get_and_clear_last_error(errors, &code, &flags);
    wire->why_not = flags ? NOT_TRUSTED : code ? NOT_SEALED : NULL;
  }
  seal_free(wire);
  wire->seal = NULL;
  return 0;
}

#elif defined(_WIN32) && !defined(CHRYSTY_OPENSSL)
struct seal {
  PSecurityFunctionTableA it;
  CredHandle mine;
  CtxtHandle talk;
  int has_mine, has_talk;
  SecPkgContext_StreamSizes sizes;
  text in, out, clear;  // sealed bytes that came, sealed bytes to send, and what came in the clear
  size_t out_at, clear_at;
};
static void seal_free(struct wire *wire) {
  struct seal *s = wire->seal;
  if (s->has_talk) s->it->DeleteSecurityContext(&s->talk);
  if (s->has_mine) s->it->FreeCredentialsHandle(&s->mine);
  free(s->in.data), free(s->out.data), free(s->clear.data);
  free(s);
}
static int seal_rest(struct wire *wire) {
  struct seal *s = wire->seal;
  while (s->out_at < s->out.length) {
    int sent = send(wire->at, s->out.data + s->out_at, (int)(s->out.length - s->out_at), 0);
    if (sent <= 0) return would_wait() ? 0 : -1;
    s->out_at += (size_t)sent;
  }
  s->out_at = s->out.length = 0;
  return 1;
}
// Takes what came into `in`: 1, 0 when nothing did yet, -1 when it was closed.
static int seal_more(struct wire *wire) {
  char piece[PIECE];
  int got = recv(wire->at, piece, sizeof piece, 0);
  if (got > 0) put_bytes(&wire->seal->in, piece, (size_t)got);
  return got > 0 ? 1 : got && would_wait() ? 0 : -1;
}
static void one_part(SecBuffer *part, unsigned long kind, void *data, size_t length) { part->BufferType = kind, part->pvBuffer = data, part->cbBuffer = (unsigned long)length; }
static SecBufferDesc all_of(SecBuffer *parts, int count) {
  SecBufferDesc all;
  all.ulVersion = SECBUFFER_VERSION, all.cBuffers = (unsigned long)count, all.pBuffers = parts;
  return all;
}
// Keeps only the last `length` bytes of what came: the rest was used.
static void seal_left(struct seal *s, size_t length) {
  if (length && length < s->in.length) memmove(s->in.data, s->in.data + s->in.length - length, length);
  s->in.length = length;
}
static int seal_open(Chrysty *p, struct wire *wire, const char *host, uint64_t until) {
  const unsigned long wanted = ISC_REQ_SEQUENCE_DETECT | ISC_REQ_REPLAY_DETECT | ISC_REQ_CONFIDENTIALITY | ISC_REQ_ALLOCATE_MEMORY | ISC_REQ_STREAM;
  struct seal *s = wire->seal = (struct seal *)need(calloc(1, sizeof *s));
  HMODULE library = LoadLibraryExA("secur32.dll", NULL, 0x800);  // Windows' own folder, no other
  FARPROC found = library ? GetProcAddress(library, "InitSecurityInterfaceA") : NULL;
  INIT_SECURITY_INTERFACE_A begin_with = NULL;
  SCHANNEL_CRED how;
  wire->why_not = NOT_SEALED;
  memcpy(&begin_with, &found, sizeof begin_with);
  if (!found || !(s->it = begin_with())) return 0;
  memset(&how, 0, sizeof how);
  how.dwVersion = SCHANNEL_CRED_VERSION;
  how.grbitEnabledProtocols = 0x800;  // SP_PROT_TLS1_2_CLIENT: nothing older
#if defined(CHRYSTY_TEST_ANY_CERTIFICATE)  // for this kit's own tests alone
  how.dwFlags = SCH_CRED_MANUAL_CRED_VALIDATION | SCH_CRED_NO_DEFAULT_CREDS | SCH_USE_STRONG_CRYPTO;
#else
  how.dwFlags = SCH_CRED_AUTO_CRED_VALIDATION | SCH_CRED_NO_DEFAULT_CREDS | SCH_USE_STRONG_CRYPTO;
#endif
  if (s->it->AcquireCredentialsHandleA(NULL, (SEC_CHAR *)UNISP_NAME_A, SECPKG_CRED_OUTBOUND, NULL, &how, NULL, NULL, &s->mine, NULL) != SEC_E_OK) return 0;
  s->has_mine = 1;
  for (;;) {
    SecBuffer in[2], out[1];
    SecBufferDesc in_all = all_of(in, 2), out_all = all_of(out, 1);
    unsigned long got = 0;
    SECURITY_STATUS now;
    int sent;
    one_part(&in[0], SECBUFFER_TOKEN, s->in.data, s->in.length);
    one_part(&in[1], SECBUFFER_EMPTY, NULL, 0);
    one_part(&out[0], SECBUFFER_TOKEN, NULL, 0);
    now = s->it->InitializeSecurityContextA(&s->mine, s->has_talk ? &s->talk : NULL, (SEC_CHAR *)host, wanted, 0, 0, s->has_talk ? &in_all : NULL, 0,
                                            s->has_talk ? NULL : &s->talk, &out_all, &got, NULL);
    if (!s->has_talk && now == SEC_I_CONTINUE_NEEDED) s->has_talk = 1;
    if (out[0].pvBuffer) {
      put_bytes(&s->out, out[0].pvBuffer, out[0].cbBuffer);
      s->it->FreeContextBuffer(out[0].pvBuffer);
    }
    while ((sent = seal_rest(wire)) == 0)
      if (!ready_soon(p, wire->at, 1, until)) return 0;
    if (now == SEC_E_UNTRUSTED_ROOT || now == SEC_E_CERT_EXPIRED || now == SEC_E_CERT_UNKNOWN || now == SEC_E_WRONG_PRINCIPAL) wire->why_not = NOT_TRUSTED;
    if (sent < 0 || (now != SEC_E_OK && now != SEC_I_CONTINUE_NEEDED && now != SEC_E_INCOMPLETE_MESSAGE && now != SEC_I_INCOMPLETE_CREDENTIALS)) return 0;
    if (now == SEC_I_INCOMPLETE_CREDENTIALS) continue;  // it asks who we are: nobody it knows
    if (now != SEC_E_INCOMPLETE_MESSAGE) seal_left(s, in[1].BufferType == SECBUFFER_EXTRA ? in[1].cbBuffer : 0);
    if (now == SEC_E_OK) return s->it->QueryContextAttributesA(&s->talk, SECPKG_ATTR_STREAM_SIZES, &s->sizes) == SEC_E_OK;
    if (now == SEC_I_CONTINUE_NEEDED && s->in.length) continue;  // its next part is here already
    while ((sent = seal_more(wire)) == 0)
      if (!ready_soon(p, wire->at, 0, until)) return 0;
    if (sent < 0) return 0;
  }
}
static int seal_get(struct wire *wire, char *to, int most) {
  struct seal *s = wire->seal;
  for (;;) {
    int came;
    if (s->clear_at < s->clear.length) {
      size_t count = s->clear.length - s->clear_at;
      if (count > (size_t)most) count = (size_t)most;
      memcpy(to, s->clear.data + s->clear_at, count);
      s->clear_at += count;
      return (int)count;
    }
    s->clear_at = s->clear.length = 0;
    if (s->in.length) {
      SecBuffer part[4];
      SecBufferDesc all = all_of(part, 4);
      SECURITY_STATUS now;
      size_t left = 0;
      int i;
      one_part(&part[0], SECBUFFER_DATA, s->in.data, s->in.length);
      for (i = 1; i < 4; i++) one_part(&part[i], SECBUFFER_EMPTY, NULL, 0);
      now = s->it->DecryptMessage(&s->talk, &all, 0, NULL);
      if (now == SEC_E_OK) {
        for (i = 0; i < 4; i++) {
          if (part[i].BufferType == SECBUFFER_DATA) put_bytes(&s->clear, part[i].pvBuffer, part[i].cbBuffer);
          if (part[i].BufferType == SECBUFFER_EXTRA) left = part[i].cbBuffer;
        }
        seal_left(s, left);
        continue;
      }
      if (now != SEC_E_INCOMPLETE_MESSAGE) return -1;
    }
    if ((came = seal_more(wire)) <= 0) return came;
  }
}
static int seal_put(struct wire *wire, const char *data, int count) {
  struct seal *s = wire->seal;
  SecBuffer part[4];
  SecBufferDesc all = all_of(part, 4);
  size_t head = s->sizes.cbHeader, tail = s->sizes.cbTrailer;
  char *room;
  int before = seal_rest(wire);
  if (before <= 0) return before;
  if (count > (int)s->sizes.cbMaximumMessage) count = (int)s->sizes.cbMaximumMessage;
  room = (char *)need(calloc(1, head + (size_t)count + tail));
  memcpy(room + head, data, (size_t)count);
  one_part(&part[0], SECBUFFER_STREAM_HEADER, room, head);
  one_part(&part[1], SECBUFFER_DATA, room + head, (size_t)count);
  one_part(&part[2], SECBUFFER_STREAM_TRAILER, room + head + count, tail);
  one_part(&part[3], SECBUFFER_EMPTY, NULL, 0);
  if (s->it->EncryptMessage(&s->talk, 0, &all, 0) != SEC_E_OK) {
    free(room);
    return -1;
  }
  put_bytes(&s->out, room, part[0].cbBuffer + part[1].cbBuffer + part[2].cbBuffer);
  free(room);
  return seal_rest(wire) < 0 ? -1 : count;
}

#else  // Linux and macOS: OpenSSL, which is looked for when an https line is opened, and not before
struct seal {
  void *library, *context, *talk;
  const void *(*TLS_client_method)(void);
  void *(*SSL_CTX_new)(const void *);
  void (*SSL_CTX_free)(void *);
  int (*SSL_CTX_set_default_verify_paths)(void *);
  long (*SSL_CTX_ctrl)(void *, int, long, void *);
  void (*SSL_CTX_set_verify)(void *, int, void *);
  void *(*SSL_new)(void *);
  void (*SSL_free)(void *);
  long (*SSL_ctrl)(void *, int, long, void *);
  int (*SSL_set1_host)(void *, const char *);
  int (*SSL_set_fd)(void *, int);
  int (*SSL_connect)(void *);
  int (*SSL_read)(void *, void *, int);
  int (*SSL_write)(void *, const void *, int);
  int (*SSL_get_error)(const void *, int);
  long (*SSL_get_verify_result)(const void *);
#if defined(__linux__)
  sigset_t signals;  // the ones this thread left out before
#endif
};
// Writing to a line that is gone raises a signal that ends a program (SIGPIPE): this thread leaves it out meanwhile.
static void leave_out_signal(struct seal *s, int on) {
#if defined(__linux__)
  sigset_t one;
  struct timespec none = {0, 0};
  sigemptyset(&one);
  sigaddset(&one, SIGPIPE);
  if (on) pthread_sigmask(SIG_BLOCK, &one, &s->signals);
  else {
    if (!sigismember(&s->signals, SIGPIPE)) while (sigtimedwait(&one, NULL, &none) > 0) {}
    pthread_sigmask(SIG_SETMASK, &s->signals, NULL);
  }
#else
  (void)s, (void)on;  // macOS leaves it out for a connection, Windows has none
#endif
}
#if defined(_WIN32)
static void *open_library(const char *name) { return (void *)LoadLibraryA(name); }
static int find_in(void *library, const char *name, void *to) {
  FARPROC found = GetProcAddress((HMODULE)library, name);
  memcpy(to, &found, sizeof found);
  return found != NULL;
}
static void close_library(void *library) { FreeLibrary((HMODULE)library); }
#else
static void *open_library(const char *name) { return dlopen(name, RTLD_NOW | RTLD_LOCAL); }
static int find_in(void *library, const char *name, void *to) {
  void *found = dlsym(library, name);
  memcpy(to, &found, sizeof found);
  return found != NULL;
}
static void close_library(void *library) { dlclose(library); }
#endif
static int seal_load(struct seal *s) {
  static const char *const names[] = {
#if defined(_WIN32)
    "libssl-3-x64.dll", "libssl-3.dll",
#elif defined(__APPLE__)
    "/opt/homebrew/opt/openssl@3/lib/libssl.3.dylib", "/usr/local/opt/openssl@3/lib/libssl.3.dylib", "libssl.3.dylib",
#else
    "libssl.so.3", "libssl.so.1.1", "libssl.so",
#endif
  };
  size_t i;
  for (i = 0; !s->library && i < sizeof names / sizeof *names; i++) s->library = open_library(names[i]);
#define FIND(NAME) find_in(s->library, #NAME, &s->NAME)
  return s->library && FIND(TLS_client_method) && FIND(SSL_CTX_new) && FIND(SSL_CTX_free) && FIND(SSL_CTX_set_default_verify_paths) && FIND(SSL_CTX_ctrl) &&
         FIND(SSL_CTX_set_verify) && FIND(SSL_new) && FIND(SSL_free) && FIND(SSL_ctrl) && FIND(SSL_set1_host) && FIND(SSL_set_fd) && FIND(SSL_connect) &&
         FIND(SSL_read) && FIND(SSL_write) && FIND(SSL_get_error) && FIND(SSL_get_verify_result);
#undef FIND
}
static void seal_free(struct wire *wire) {
  struct seal *s = wire->seal;
  if (s->talk) s->SSL_free(s->talk);
  if (s->context) s->SSL_CTX_free(s->context);
  if (s->library) close_library(s->library);
  leave_out_signal(s, 0);
  free(s);
}
static int seal_got(struct seal *s, int count) {
  int why = count > 0 ? 0 : s->SSL_get_error(s->talk, count);
  return count > 0 ? count : why == 2 || why == 3 ? 0 : -1;  // SSL_ERROR_WANT_READ, SSL_ERROR_WANT_WRITE
}
static int seal_get(struct wire *wire, char *to, int most) { return seal_got(wire->seal, wire->seal->SSL_read(wire->seal->talk, to, most)); }
static int seal_put(struct wire *wire, const char *data, int count) { return seal_got(wire->seal, wire->seal->SSL_write(wire->seal->talk, data, count)); }
static int seal_rest(struct wire *wire) { (void)wire; return 1; }
static int seal_open(Chrysty *p, struct wire *wire, const char *host, uint64_t until) {
  struct seal *s = wire->seal = (struct seal *)need(calloc(1, sizeof *s));
  int done;
  leave_out_signal(s, 1);
  wire->why_not = "an https line needs OpenSSL on this computer (sudo apt install openssl, or brew install openssl)";
  if (!seal_load(s) || !(s->context = s->SSL_CTX_new(s->TLS_client_method()))) return 0;
  wire->why_not = NOT_SEALED;
  s->SSL_CTX_set_default_verify_paths(s->context);
  s->SSL_CTX_set_verify(s->context, 1, NULL);  // SSL_VERIFY_PEER
  s->SSL_CTX_ctrl(s->context, 123, 0x0303, NULL);  // SSL_CTX_set_min_proto_version: TLS 1.2
  s->SSL_CTX_ctrl(s->context, 33, 1 | 2, NULL);  // SSL_CTX_set_mode: part of what is written, from a buffer that may move
  if (!(s->talk = s->SSL_new(s->context))) return 0;
  s->SSL_ctrl(s->talk, 55, 0, (void *)(uintptr_t)host);  // SSL_set_tlsext_host_name
  if (!s->SSL_set1_host(s->talk, host) || !s->SSL_set_fd(s->talk, (int)wire->at)) return 0;
  while ((done = s->SSL_connect(s->talk)) != 1) {
    int why = s->SSL_get_error(s->talk, done);
    if (why != 2 && why != 3) {
      if (s->SSL_get_verify_result(s->talk) != 0) wire->why_not = NOT_TRUSTED;
      return 0;
    }
    if (!ready_soon(p, wire->at, why == 3, until)) return 0;
  }
  return 1;
}
#endif

// What came: how many bytes, 0 when there is nothing yet, -1 when it was closed.
static int wire_get(struct wire *wire, char *to, int most) {
  int got;
  if (wire->seal) return seal_get(wire, to, most);
  got = (int)recv(wire->at, to, most, 0);
  return got > 0 ? got : got && would_wait() ? 0 : -1;
}
static void wire_close(struct wire *wire) {
  if (wire->seal) seal_free(wire);
  if (wire->at != NOBODY) hang_up(wire->at);
  wire->at = NOBODY;
  wire->seal = NULL;
}
// All of it, by `until`. 0: then the connection is of no use any more. Nothing is heard meanwhile: so once something
// moves, what goes to the line has a second at most, and never goes past its two seconds without news.
static int send_all(Chrysty *p, struct wire *wire, const char *data, size_t length, uint64_t *until) {
#if defined(MSG_NOSIGNAL)
  const int how = MSG_NOSIGNAL;
#else
  const int how = 0;
#endif
  for (;;) {
    const int most = length > 16384 ? 16384 : (int)length;
    int sent;
    if (!length) {
      if (!wire->seal || (sent = seal_rest(wire)) == 1) return 1;
    } else {
      sent = wire->seal ? seal_put(wire, data, most) : (int)send(wire->at, data, most, how);
      if (!wire->seal && sent <= 0) sent = would_wait() ? 0 : -1;
      if (sent > 0) data += sent, length -= (size_t)sent;
    }
    if (sent < 0) return 0;
    if (wire == &p->line_ws.wire && armed(p)) {
      const uint64_t soon = now_ms() + 1000;
      if (*until > soon) *until = soon;
      if (*until > p->stop_by) *until = p->stop_by;
    }
    if ((length || !sent) && now_ms() >= *until) return 0;
    if (!sent && !ready(wire->at, 1, 20)) {
      if (leaving(p)) return 0;
      watch(p);
    }
  }
}

static int reach(Chrysty *p, struct wire *wire, const struct address *where, uint64_t until) {
  struct addrinfo wanted, *found = NULL, *one;
  connection c = NOBODY;
  wire->at = NOBODY;
  wire->seal = NULL;
  wire->why_not = NULL;
#if defined(ESP_PLATFORM)
  if (!on_a_network()) {
    wire->why_not = "it has no Wi-Fi yet";
    return 0;
  }
  if (where->sealed) return seal_reach(p, wire, where, until);
#endif
  memset(&wanted, 0, sizeof wanted);
  wanted.ai_socktype = SOCK_STREAM;
  if (getaddrinfo(where->host, where->port, &wanted, &found)) return 0;
  for (one = found; one && c == NOBODY && !leaving(p); one = one->ai_next) {
    int on = 1, error = 0;
    socklen_t size = sizeof error;
    if ((c = socket(one->ai_family, one->ai_socktype, one->ai_protocol)) == NOBODY) continue;
#if defined(_WIN32)
    { u_long later = 1; ioctlsocket(c, FIONBIO, &later); }
#else
    fcntl(c, F_SETFL, fcntl(c, F_GETFL, 0) | O_NONBLOCK);
#if !defined(ESP_PLATFORM)
    fcntl(c, F_SETFD, FD_CLOEXEC);
#endif
#endif
#if defined(SO_NOSIGPIPE)
    setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, (const char *)&on, sizeof on);
#endif
    setsockopt(c, IPPROTO_TCP, TCP_NODELAY, (const char *)&on, sizeof on);  // a Stop never waits for more to send
    if (connect(c, one->ai_addr, (socklen_t)one->ai_addrlen) &&
        (!would_wait() || !ready_soon(p, c, 1, until) || getsockopt(c, SOL_SOCKET, SO_ERROR, (char *)&error, &size) || error)) {
      hang_up(c);
      c = NOBODY;
    }
  }
  freeaddrinfo(found);
  if ((wire->at = c) == NOBODY) return 0;
#if !defined(ESP_PLATFORM)
  if (where->sealed && !seal_open(p, wire, where->host, until)) {
    wire_close(wire);
    return 0;
  }
#endif
  return 1;
}

// Reads until `text` holds the end of the headers, or everything the other side had to say. 0 when it said nothing.
static size_t read_answer(Chrysty *p, struct wire *wire, text *to, int headers_only, uint64_t until) {
  char piece[PIECE];
  while (to->length < MESSAGE_MOST) {
    int got = wire_get(wire, piece, headers_only ? 1 : (int)sizeof piece);
    if (got > 0) {
      put_bytes(to, piece, (size_t)got);
      if (headers_only && to->length >= 4 && !memcmp(to->data + to->length - 4, "\r\n\r\n", 4)) break;
    } else if (got < 0 || !ready_soon(p, wire->at, 0, until)) break;
  }
  return to->length;
}

static const char *header(const char *answer, const char *name) {
  size_t length = strlen(name), i;
  const char *line = answer;
  while ((line = strstr(line, "\r\n")) != NULL && line[2] != '\r') {
    line += 2;
    for (i = 0; i < length && (line[i] | 32) == (name[i] | 32); i++) {}
    if (i == length && line[i] == ':') return line + i + 1 + strspn(line + i + 1, " ");
  }
  return NULL;
}
static int status_of(const text *answer) { return answer->length > 12 && !strncmp(answer->data, "HTTP/1.", 7) ? atoi(answer->data + 9) : 0; }

static void put_header(text *to, const char *name, const char *value, const char *more, const char *end) {
  put(to, name), put(to, ": "), put(to, value), put(to, more), put(to, end), put(to, "\r\n");
}
static void put_host(text *to, const struct address *where) {
  int six = strchr(where->host, ':') != NULL;
  put(to, six ? "Host: [" : "Host: "), put(to, where->host), put(to, six ? "]" : "");
  if (strcmp(where->port, where->sealed ? "443" : "80")) put(to, ":"), put(to, where->port);
  put(to, "\r\n");
}

// Asks once. The answer's status (0: nobody there, and why when that is known), and its JSON in `body`, to free.
static int ask(Chrysty *p, const char *line, const char *path, const char *key, const text *question, char **body, const char **why_not) {
  struct address where;
  uint64_t until = now_ms() + ANSWER_MS;
  text request = NEW, answer = NEW, whole = NEW;
  char number[24];
  const char *at;
  int status;
  struct wire wire = {NOBODY, NULL, NULL};
  *body = NULL;
  *why_not = NULL;
  if (!read_address(line, &where) || !reach(p, &wire, &where, until)) {
    *why_not = wire.why_not;
    return 0;
  }
  put(&request, "POST "), put(&request, path), put(&request, " HTTP/1.1\r\n");
  put_host(&request, &where);
  snprintf(number, sizeof number, "%lu", (unsigned long)question->length);
  put_header(&request, "Content-Type", "application/json", "", "");
  put_header(&request, "Content-Length", number, "", "");
  put_header(&request, "User-Agent", "chrysty-", p->language, "/" CHRYSTY_VERSION);
  if (key) put_header(&request, "Authorization", "Bearer ", key, "");
  put(&request, "Connection: close\r\n\r\n");
  put_bytes(&request, question->data, question->length);
  if (send_all(p, &wire, request.data, request.length, &until)) read_answer(p, &wire, &answer, 0, until);
  wire_close(&wire);
  status = status_of(&answer);
  at = status ? strstr(answer.data, "\r\n\r\n") : NULL;
  if (at) {
    const char *how = header(answer.data, "transfer-encoding");
    at += 4;
    if (how && (*how | 32) == 'c') {  // in pieces, each with its length first
      for (;;) {
        unsigned long length = strtoul(at, NULL, 16);
        const char *start = strstr(at, "\r\n");
        if (!length || !start || length > (size_t)(answer.data + answer.length - start - 2)) break;
        put_bytes(&whole, start + 2, length);
        at = start + 2 + length + strspn(start + 2 + length, "\r\n");
      }
    } else put(&whole, at);
  }
  free(request.data);
  free(answer.data);
  *body = whole.data;
  return status;
}

// --- Its key ---

#define ONLINE "https://intelligence.chrysty.dev"
#define ITS_CODE "the code from the Studio (" ONLINE "/studio: Connect a device)"

#if defined(ESP_PLATFORM)
// A chip has no settings and no files. It keeps its key and its rules in its own memory (NVS): they stay when it is
// turned off, and when a new sketch is put on it.
static char *setting(const char *name) { (void)name; return NULL; }
static char *kept_as(Chrysty *p, char kind) {
  unsigned char hash[20];
  char name[16];
  sha1(p->program ? p->program : "", p->program ? strlen(p->program) : 0, hash);
  snprintf(name, sizeof name, "%c%02x%02x%02x%02x%02x", kind, hash[0], hash[1], hash[2], hash[3], hash[4]);
  return copy(name, 15);
}
static char *key_file(Chrysty *p) { return kept_as(p, 'k'); }
static char *rules_file(Chrysty *p) { return kept_as(p, 'r'); }
static char *read_file(const char *name) {
  nvs_handle_t memory;
  size_t length = 0;
  char *kept = NULL;
  nvs_flash_init();
  if (nvs_open("chrysty", NVS_READONLY, &memory) != ESP_OK) return NULL;
  if (nvs_get_blob(memory, name, NULL, &length) == ESP_OK && length) {
    kept = (char *)need(calloc(1, length + 1));
    if (nvs_get_blob(memory, name, kept, &length) != ESP_OK) free(kept), kept = NULL;
  }
  nvs_close(memory);
  return kept;
}
static int write_file(const char *name, const char *words) {
  nvs_handle_t memory;
  char *before = read_file(name);
  int kept = before && !strcmp(before, words);  // its memory wears out: the same is never written twice
  free(before);
  if (kept) return 1;
  if (nvs_open("chrysty", NVS_READWRITE, &memory) != ESP_OK) return 0;
  kept = nvs_set_blob(memory, name, words, strlen(words)) == ESP_OK && nvs_commit(memory) == ESP_OK;
  nvs_close(memory);
  return kept;
}
static void remove_file(const char *name) {
  nvs_handle_t memory;
  if (nvs_open("chrysty", NVS_READWRITE, &memory) != ESP_OK) return;
  nvs_erase_key(memory, name);
  nvs_commit(memory);
  nvs_close(memory);
}

#else
// A setting of this computer, to free; NULL when it isn't there.
static char *setting(const char *name) {
#if defined(_WIN32)
  wchar_t wide[64], value[2048];
  char bytes[6144];
  int length;
  MultiByteToWideChar(CP_UTF8, 0, name, -1, wide, 64);
  length = (int)GetEnvironmentVariableW(wide, value, 2048);
  if (length <= 0 || length >= 2048 || !WideCharToMultiByte(CP_UTF8, 0, value, -1, bytes, sizeof bytes, NULL, NULL)) return NULL;
  return copy(bytes, sizeof bytes);
#else
  const char *value = getenv(name);
  text same = NEW;
  if (!value || !*value) return NULL;
  put(&same, value);
  return same.data;
#endif
}

#if defined(_WIN32)
static wchar_t *wide_of(const char *path, wchar_t *to, int room) { return MultiByteToWideChar(CP_UTF8, 0, path, -1, to, room) ? to : NULL; }
#endif
static FILE *open_file(const char *path, int to_write) {
#if defined(_WIN32)
  wchar_t wide[2048];
  return wide_of(path, wide, 2048) ? _wfopen(wide, to_write ? L"wb" : L"rb") : NULL;
#else
  int file;
  if (!to_write) return fopen(path, "rb");
  file = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0600);  // for you alone
  return file < 0 ? NULL : fdopen(file, "wb");
#endif
}
static void make_folder(const char *path) {
#if defined(_WIN32)
  wchar_t wide[2048];
  if (wide_of(path, wide, 2048)) CreateDirectoryW(wide, NULL);
#else
  mkdir(path, 0700);
#endif
}
static int move_file(const char *from, const char *to) {
#if defined(_WIN32)
  wchar_t wide[2048], there[2048];
  return wide_of(from, wide, 2048) && wide_of(to, there, 2048) && MoveFileExW(wide, there, MOVEFILE_REPLACE_EXISTING);
#else
  return !rename(from, to);
#endif
}
static void remove_file(const char *path) {
#if defined(_WIN32)
  wchar_t wide[2048];
  if (wide_of(path, wide, 2048)) DeleteFileW(wide);
#else
  remove(path);
#endif
}

// Where this program's key is kept: in your own folder, never in the project, where it could end up on GitHub. One
// program is one product: started again, it is the same one.
static char *key_file(Chrysty *p) {
  char *home = setting("CHRYSTY_HOME"), *user;
  text path = NEW, program = NEW;
  unsigned char hash[20];
  int i;
#if defined(_WIN32)
  wchar_t wide[2048];
  char bytes[6144];
  DWORD length = GetModuleFileNameW(NULL, wide, 2048);
  if (length && length < 2048 && WideCharToMultiByte(CP_UTF8, 0, wide, -1, bytes, sizeof bytes, NULL, NULL)) put(&program, bytes);
  for (i = 0; i < (int)program.length; i++)
    if (program.data[i] >= 'A' && program.data[i] <= 'Z') program.data[i] |= 32;
#else
  char bytes[4096] = "";
#if defined(__APPLE__)
  uint32_t size = sizeof bytes;
  if (_NSGetExecutablePath(bytes, &size)) bytes[0] = 0;
#else
  ssize_t length = readlink("/proc/self/exe", bytes, sizeof bytes - 1);
  bytes[length > 0 ? length : 0] = 0;
#endif
  if (!*bytes && !getcwd(bytes, sizeof bytes)) bytes[0] = 0;
  put(&program, bytes);
#endif
  if (p->program) put(&program, "#"), put(&program, p->program);
  sha1(program.data, program.length, hash);
  free(program.data);
  if (home) put(&path, home);
  else {
#if defined(_WIN32)
    user = setting("USERPROFILE");
#else
    user = setting("HOME");
#endif
    put(&path, user ? user : "."), put(&path, "/.chrysty");
    free(user);
  }
  free(home);
  make_folder(path.data);
  put(&path, "/products");
  make_folder(path.data);
  put(&path, "/");
  for (i = 0; i < 10; i++) {
    char two[3];
    snprintf(two, sizeof two, "%02x", hash[i]);
    put(&path, two);
  }
  put(&path, ".json");
  return path.data;
}

// Its rules, next to its key: it follows them with no internet too.
static char *rules_file(Chrysty *p) {
  char *key = key_file(p);
  text path = NEW;
  put_bytes(&path, key, strlen(key) - strlen(".json")), put(&path, ".rules.json");
  free(key);
  return path.data;
}

// What a file holds, to free, or NULL.
static char *read_file(const char *path) {
  char piece[512];
  text kept = NEW;
  size_t got;
  FILE *file = open_file(path, 0);
  if (!file) return NULL;
  while ((got = fread(piece, 1, sizeof piece, file)) > 0 && kept.length < MESSAGE_MOST) put_bytes(&kept, piece, got);
  fclose(file);
  return kept.data;
}
// Whole or not at all: a computer turned off meanwhile never leaves half a key.
static int write_file(const char *path, const char *words) {
  text first = NEW;
  size_t length = strlen(words);
  int kept = 0;
  FILE *file;
  put(&first, path), put(&first, ".tmp");
  if ((file = open_file(first.data, 1)) != NULL) {
    kept = fwrite(words, 1, length, file) == length;
    kept = !fclose(file) && kept && move_file(first.data, path);
  }
  free(first.data);
  return kept;
}
#endif

// What a code is known by, once it was used: never the code itself.
static void mark_of(const char *code, char mark[21]) {
  unsigned char hash[20];
  char bare[100];
  size_t length = 0;
  int i;
  for (; *code && length < sizeof bare; code++) {
    if ((*code >= '0' && *code <= '9') || (*code >= 'A' && *code <= 'Z')) bare[length++] = *code;
    else if (*code >= 'a' && *code <= 'z') bare[length++] = (char)(*code - 32);
  }
  sha1(bare, length, hash);
  for (i = 0; i < 10; i++) snprintf(mark + i * 2, 3, "%02x", hash[i]);
}

// The code it was given: in the program, or from outside of it.
static char *given_code(Chrysty *p) { return p->code ? copy(p->code, 100) : setting("CHRYSTY_CODE"); }

static void read_key(Chrysty *p, const char *given) {
  char *path = key_file(p), *kept = read_file(path);
  free(path);
  if (kept && after(kept, 0)) {
    char *key = words_of(member(kept, "key"), 300), *line = words_of(member(kept, "line"), 1000);
    char *claim = words_of(member(kept, "claim"), 40), *next = words_of(member(kept, "next"), 300), *code = words_of(member(kept, "code"), 20), mark[21];
    int same = 1;
    // Another code connects it anew (a chip is one product, whatever its sketch is called). But one that somebody bought
    // stays theirs, whatever an update of its program says.
    if (given && !*claim) mark_of(given, mark), same = !strcmp(code, mark);
    if (*key && *line && same) {
      char *rules = rules_file(p), *known = read_file(rules);
      snprintf(p->mark, sizeof p->mark, "%s", code);
      lock(p);
      set(&p->key, key), set(&p->key_line, line), set(&p->claim, claim), set(&p->next, next);
      unlock(p);
      learn_rules(p, known);  // from its first second, also when no line can be reached
      free(rules), free(known);
    }
    free(key), free(line), free(claim), free(next), free(code);
  }
  free(kept);
}
static void write_key(Chrysty *p) {
  char *path = key_file(p);
  text kept = NEW;
  put(&kept, "{\"line\":"), put_quoted(&kept, p->key_line), put(&kept, ",\"key\":"), put_quoted(&kept, p->key);
  if (p->claim) put(&kept, ",\"claim\":"), put_quoted(&kept, p->claim);
  if (p->next) put(&kept, ",\"next\":"), put_quoted(&kept, p->next);
  if (*p->mark && !p->claim) put(&kept, ",\"code\":"), put_quoted(&kept, p->mark);
  put(&kept, "}\n");
  if (!write_file(path, kept.data)) say(p, "its key can't be kept in %s: it will need a new code each time it starts", path);
  free(kept.data);
  free(path);
}
static void forget_rules(Chrysty *p) {
  char *rules = rules_file(p);
  remove_file(rules);
  free(rules);
}
static void forget_key(Chrysty *p) {
  char *path = key_file(p);
  remove_file(path);
  free(path);
  forget_rules(p);
  *p->mark = 0;
  lock(p);
  set(&p->key, NULL), set(&p->claim, NULL), set(&p->next, NULL);
  unlock(p);
  learn_rules(p, NULL);
}
// The key it has just been given is taken (1), or it opens nothing and the one before does (0).
static void next_key(Chrysty *p, int taken) {
  lock(p);
  if (taken) set(&p->key, p->next);
  set(&p->next, NULL);
  unlock(p);
  write_key(p);
}
// What its screen shows while nobody has it: its code. NULL: somebody does. Each of them told once.
static void show(Chrysty *p, const char *code) {
  int now = code ? 1 : 2, i;
  if (now == p->shown) return;
  p->shown = now;
  for (i = 0; i < p->show_count; i++) p->shows[i].run(code, p->shows[i].data);
}

// It stops for good, and why.
static void fail(Chrysty *p, const char *format, ...) {
  char words[512];
  va_list given;
  va_start(given, format);
  vsnprintf(words, sizeof words, format, given);
  va_end(given);
  say(p, "%s", words);
  lock(p);
  p->why = keep(p, copy(words, 500));
  p->closing = 1;
  unlock(p);
}
// Something that may pass: said once, and tried again.
static void trouble(Chrysty *p, const char *format, ...) {
  char words[512];
  va_list given;
  va_start(given, format);
  vsnprintf(words, sizeof words, format, given);
  va_end(given);
  if (!p->trouble || strcmp(p->trouble, words)) say(p, "%s", words);
  set(&p->trouble, words);
}

// The line isn't there, or not as it should be.
static void not_there(Chrysty *p, const char *line, int status, const char *why_not) {
  struct address where;
  if (!read_address(line, &where)) fail(p, "\"%s\" is not the address of a line: it begins with https:// or http://", line);
  else if (status == 429) trouble(p, "Many products connect from here right now. Trying again...");
  else if (status) trouble(p, "the line answered %d. Trying again...", status);
  else if (why_not) trouble(p, "%s: %s. Trying again...", line, why_not);
  else trouble(p, "Nobody answers at %s. Trying again...", line);
}

static char *place(const char *given, const char *name, const char *otherwise) {
  char *found = given ? copy(given, 1000) : setting(name);
  if (!found) found = copy(otherwise, 1000);
  while (*found && found[strlen(found) - 1] == '/') found[strlen(found) - 1] = 0;
  return found;
}

// The key for a code from the Studio. The code works once: 1 when it doesn't work.
static int pair(Chrysty *p, const char *line, const char *code, int given) {
  text question = NEW;
  char *body, *key, *error, *claim;
  const char *unit, *why_not;
  int status, wrong_code;
  put(&question, "{\"code\":"), put_quoted(&question, code);
  put(&question, ",\"name\":\"Product\",\"lib\":\""), put(&question, p->language), put(&question, "/" CHRYSTY_VERSION "\",\"about\":");
  put_quoted(&question, p->about), put(&question, "}");
  status = ask(p, line, "/v1/pair", NULL, &question, &body, &why_not);
  key = words_of(member(body, "key"), 300);
  error = words_of(member(body, "error"), 100);
  claim = words_of(member(body, "claim"), 40);
  unit = member(body, "unit");
  if (*key) {
    lock(p);
    set(&p->key, key), set(&p->key_line, line), set(&p->claim, unit && *unit == 't' ? claim : NULL), set(&p->next, NULL);
    unlock(p);
    if (given) mark_of(code, p->mark);
    else *p->mark = 0;
    forget_rules(p);  // of what it was before
    write_key(p);
  }
  wrong_code = !strcmp(error, "bad_code");
  if (*key || wrong_code) set(&p->typed, NULL);
  else if (!strcmp(error, "full")) fail(p, "%s", "This product has as many devices as it may have now. Its maker can add credit in the Studio, or write to support@chrysty.dev.");
  else if (*error && status != 429) trouble(p, "the line answered %d %s. Trying again...", status, error);
  else if (!leaving(p)) not_there(p, line, status, why_not);
  free(key);
  free(error);
  free(claim);
  free(body);
  free(question.data);
  return wrong_code;
}

#if !defined(ESP_PLATFORM)
// Whether somebody sits at its terminal.
static int somebody(Chrysty *p) {
#if defined(_WIN32)
  DWORD mode;
  if (!GetConsoleMode(GetStdHandle(STD_INPUT_HANDLE), &mode) || !GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE), &mode)) return 0;
#else
  if (!isatty(0) || !isatty(1) || tcgetpgrp(0) != getpgrp()) return 0;
#endif
  return !p->silent && !p->log;
}
// Enter is its button.
static void look_at_keys(Chrysty *p) {
#if defined(_WIN32)
  while (_kbhit()) {
    const int one = _getch();
    if (one == '\r' || one == '\n') chrysty_talk(p);
  }
#else
  char words[100];
  ssize_t got;
  if (!ready(0, 0, 0)) return;
  got = read(0, words, sizeof words);
  if (got <= 0) p->keys = 0;  // Ctrl+D: nothing more comes from here
  else if (memchr(words, '\n', (size_t)got)) chrysty_talk(p);
#endif
}
// Somebody sits at the terminal: they type the code. 0 when nobody can be asked. (In the background, reading would put
// the whole program to sleep.)
static int type_code(Chrysty *p) {
  char words[100];
  size_t length = 0;
  if (!somebody(p)) return 0;
  printf("chrysty: Type " ITS_CODE ": ");
  fflush(stdout);
  while (rest(p, 40)) {
#if defined(_WIN32)
    while (_kbhit()) {
      int one = _getch();
      if (one == '\r' || one == '\n') {
        printf("\n");
        set(&p->typed, length ? (words[length] = 0, words) : NULL);
        return 1;
      }
      if (!one || one == 224) _getch();  // an arrow: two keys
      else if (one == '\b' && length) length--, printf("\b \b");
      else if (one > ' ' && one <= '~' && length < sizeof words - 1) words[length++] = (char)one, putchar(one);
      fflush(stdout);
    }
#else
    fd_set typed;
    struct timeval now = {0, 0};
    FD_ZERO(&typed);
    FD_SET(0, &typed);
    if (select(1, &typed, NULL, NULL, &now) > 0) {
      ssize_t got = read(0, words, sizeof words - 1), i;
      if (got <= 0) return 0;  // Ctrl+D: they won't
      for (i = 0; i < got; i++)
        if (words[i] > ' ' && words[i] <= '~') words[length++] = words[i];
      set(&p->typed, length ? (words[length] = 0, words) : NULL);
      return 1;
    }
#endif
  }
  return 0;
}
#endif

#if !defined(ESP_PLATFORM)
// With no code: the Studio running on this computer gives one, for the product it has open. 1 when somebody typed one.
static int ask_studio(Chrysty *p) {
  char *studio = place(NULL, "CHRYSTY_STUDIO", "http://127.0.0.1:4747"), *body, *line, *code;
  const char *why_not;
  text question = NEW;
  int status, typed = 0;
  put(&question, "{\"lib\":\""), put(&question, p->language), put(&question, "/" CHRYSTY_VERSION "\",\"about\":"), put_quoted(&question, p->about);
  put(&question, ",\"program\":"), put_quoted(&question, p->program), put(&question, "}");
  status = ask(p, studio, "/api/connect", NULL, &question, &body, &why_not);
  line = words_of(member(body, "line"), 1000);
  code = words_of(member(body, "code"), 100);
  if (*line && *code) {
    if (pair(p, line, code, 0)) fail(p, "The Studio's code didn't work. Start your program again.");
  } else if (status) trouble(p, "the Studio answered %d", status);
  else if (why_not) not_there(p, studio, 0, why_not);
  else if (!leaving(p) && !(typed = type_code(p)) && !leaving(p))
    trouble(p, "It needs " ITS_CODE ": give it once, CHRYSTY_CODE=YOUR-CODE. Trying again...");
  free(line);
  free(code);
  free(body);
  free(question.data);
  free(studio);
  return typed;
}
#endif

static void find_key(Chrysty *p) {
  char *code = given_code(p);
  int again = 1;
  read_key(p, code);
  while (!p->key && again && !leaving(p)) {
    again = 0;
    if (code || p->typed) {
      char *line = place(p->line_given, "CHRYSTY_LINE", ONLINE);
      if (pair(p, line, code ? code : p->typed, 1)) {
        // A device key has 20 letters, a code has six.
        const char *why = code && strlen(code) > 12 ? "That device key didn't work. Make a new one in the Studio, under API keys."
                                                    : "That code didn't work: it works once, for ten minutes. Get a new one in the Studio.";
        if (code) fail(p, "%s", why);
#if !defined(ESP_PLATFORM)
        else say(p, "%s", why), again = type_code(p);
#endif
      }
      free(line);
    } else {
#if defined(ESP_PLATFORM)
      fail(p, "it has no code yet. In the Studio: Connect a device, By hand, Arduino. It goes in your sketch: robot.code(\"...\")");
#else
      again = ask_studio(p);
#endif
    }
  }
  free(code);
}

int chrysty_reset(Chrysty *p) {
  char *keys[2], *line;
  text question = NEW;
  int had = -1, i;
  lock(p);
  // The line may have taken its new key already, and then the old one opens nothing.
  keys[0] = p->next ? copy(p->next, 300) : NULL;
  keys[1] = p->key ? copy(p->key, 300) : NULL;
  line = p->started && p->key && p->key_line ? copy(p->key_line, 1000) : NULL;
  unlock(p);
  put(&question, "{}");
  if (!line) say(p, "it isn't connected yet: it can't be given back now");
  for (i = 0; line && i < 2; i++) {
    char *body, *error;
    const char *why_not;
    int status;
    if (!keys[i]) continue;
    status = ask(p, line, "/v1/reset", keys[i], &question, &body, &why_not);
    error = words_of(member(body, "error"), 60);
    if (status == 200) {
      const char *released = member(body, "released");
      had = released && *released == 't';
    } else if (!status) say(p, "Nobody answers at %s: it is still theirs. Try again in a moment.", line);
    else if (!strcmp(error, "not_unit")) say(p, "only one that was started with a device key is given back like this: remove this device in the Studio");
    else if (status != 401 || i) say(p, "the line answered %d %s", status, error);
    free(error);
    free(body);
    if (status != 401) break;
  }
  free(question.data);
  free(keys[0]), free(keys[1]), free(line);
  return had;
}

// --- The WebSocket ---

static int send_frame(Chrysty *p, struct ws *ws, int kind, const char *data, size_t length, int patience) {
  uint64_t until = now_ms() + (uint64_t)patience;
  unsigned char mask[4];
  char piece[PIECE + 14];
  size_t size = 2, at = 0, i;
  piece[0] = (char)(0x80 | kind);
  if (length < 126) piece[1] = (char)(0x80 | length);
  else if (length < 65536) piece[1] = (char)(0x80 | 126), piece[2] = (char)(length >> 8), piece[3] = (char)length, size = 4;
  else {
    piece[1] = (char)(0x80 | 127), size = 10;
    for (i = 0; i < 8; i++) piece[2 + i] = (char)((uint64_t)length >> (56 - i * 8));
  }
  randomly(mask, 4);
  memcpy(piece + size, mask, 4);
  size += 4;
  do {
    for (; size < sizeof piece && at < length; size++, at++) piece[size] = (char)(data[at] ^ mask[at % 4]);
    if (!send_all(p, &ws->wire, piece, size, &until)) return 0;
    size = 0;
  } while (at < length);
  return 1;
}
// To the line.
static int send_line(Chrysty *p, int kind, const char *data, size_t length) { return send_frame(p, &p->line_ws, kind, data, length, kind == 2 ? PHOTO_MS : 2500); }
static int send_words(Chrysty *p, const char *words) { return send_line(p, 1, words, strlen(words)); }

// Opens one: 101 when it is open, else what the other side answered (0: nobody there, `why_not` in its wire).
static int open_ws(Chrysty *p, struct ws *ws, const char *address, const char *path, const char *key, const char *kind) {
  struct address where;
  uint64_t until = now_ms() + ANSWER_MS;
  text request = NEW, answer = NEW;
  unsigned char nonce[16], hash[20];
  char own[32], check[80], expected[32];
  const char *accepted;
  int status;
  ws->in_length = ws->message.length = 0;
  if (!read_address(address, &where) || !reach(p, &ws->wire, &where, until)) return 0;
  randomly(nonce, sizeof nonce);
  base64(nonce, sizeof nonce, own);
  put(&request, "GET "), put(&request, path), put(&request, " HTTP/1.1\r\n");
  put_host(&request, &where);
  put(&request, "Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n");
  if (kind) put_header(&request, "Sec-WebSocket-Protocol", kind, "", "");
  put_header(&request, "Sec-WebSocket-Key", own, "", "");
  if (key) put_header(&request, "Authorization", "Bearer ", key, "");
  put_header(&request, "User-Agent", "chrysty-", p->language, "/" CHRYSTY_VERSION);
  put(&request, "\r\n");
  if (send_all(p, &ws->wire, request.data, request.length, &until)) read_answer(p, &ws->wire, &answer, 1, until);
  status = status_of(&answer);
  snprintf(check, sizeof check, "%s258EAFA5-E914-47DA-95CA-C5AB0DC85B11", own);
  sha1(check, strlen(check), hash);
  base64(hash, sizeof hash, expected);
  accepted = status == 101 ? header(answer.data, "sec-websocket-accept") : NULL;
  if (status == 101 && (!accepted || strncmp(accepted, expected, strlen(expected)))) status = 0;
  if (status != 101) wire_close(&ws->wire);
  free(request.data);
  free(answer.data);
  return status;
}

// Reads what came. 1: one whole message is in ws->message, 0: nothing whole yet, below 0: closed (minus its code).
static int read_message(Chrysty *p, struct ws *ws) {
  for (;;) {
    const unsigned char *in = ws->in;
    size_t head = 2, length, i;
    int got;
    if (ws->in_length >= 2) {
      length = in[1] & 127;
      if (length == 126) head = 4;
      if (length == 127) head = 10;
      if (in[1] & 128) return -1002;  // the line never masks what it sends
      if (ws->in_length >= head) {
        if (head > 2)
          for (length = 0, i = 2; i < head; i++) length = length << 8 | in[i];
        if (length > MESSAGE_MOST || ws->message.length + length > MESSAGE_MOST) return -1009;
        if (ws->in_length >= head + length) {
          int kind = in[0] & 15, last = in[0] & 128, whole = 0, code = 0;
          if (kind == 8) code = length >= 2 ? in[head] << 8 | in[head + 1] : 1005;
          else if (kind == 9) send_frame(p, ws, 10, (const char *)in + head, length, 1000);
          else if (kind < 3) {
            if (kind) ws->message.length = 0, ws->binary = kind == 2;
            put_bytes(&ws->message, in + head, length);
            whole = last != 0;
          }
          if (code == BAD_HELLO && length > 2) {
            ws->message.length = 0;
            put_bytes(&ws->message, in + head + 2, length - 2);  // what it couldn't read
          }
          ws->in_length -= head + length;
          memmove(ws->in, ws->in + head + length, ws->in_length);
          if (code) return -code;
          if (whole) return 1;
          continue;
        }
      }
    }
    if (ws->in_room - ws->in_length < PIECE) ws->in = (unsigned char *)need(realloc(ws->in, ws->in_room = ws->in_room * 2 + PIECE * 2));
    got = wire_get(&ws->wire, (char *)ws->in + ws->in_length, PIECE);
    if (got <= 0) return got < 0 ? -1006 : 0;
    ws->in_length += (size_t)got;
  }
}
static void close_ws(struct ws *ws) {
  wire_close(&ws->wire);
  free(ws->in), free(ws->message.data);
  memset(ws, 0, sizeof *ws);
  ws->wire.at = NOBODY;
}

// --- A talk, by its own microphone and loudspeaker ---

// Under the lock, for its face.
static void shows(Chrysty *p, int does) {
  if (p->does == does) return;
  p->does = does;
  p->since = now_ms();
  if (does == IDLE) p->feels = 0;
}

// Under the lock. What there is no room for is left out.
static void put_sound(struct sound *to, const int16_t *data, size_t count) {
  size_t i;
  for (i = 0; i < count && to->count < to->room; i++) to->data[(to->from + to->count++) % to->room] = data[i];
}
static size_t take_sound(struct sound *from, int16_t *data, size_t most) {
  size_t i;
  for (i = 0; i < most && from->count; i++, from->count--) {
    data[i] = from->data[from->from];
    from->from = (from->from + 1) % from->room;
  }
  return i;
}
// Two soft notes: rising, it listens; falling, it no longer does.
static void chime(struct talk *t, int up) {
  // How far a wave turns in one sample, at 587, 660 and 880 waves a second: two notes need no library of mathematics.
  static const float turns[3][2] = {{0.97354900f, 0.22847831f}, {0.96660010f, 0.25628937f}, {0.94088077f, 0.33873792f}};
  const float fades = 0.99862594f;
  int n, i;
  for (n = 0; n < 2; n++) {
    const float *turn = turns[up ? 1 + n : n ? 0 : 2];
    float x = 0, y = 7000;
    for (i = 0; i < SOUND_RATE * 11 / 100; i++) {
      const float next = (x * turn[0] + y * turn[1]) * fades;
      const int16_t one = (int16_t)(i < 160 ? x * (float)i / 160 : x);
      y = (y * turn[0] - x * turn[1]) * fades;
      x = next;
      put_sound(&t->said, &one, 1);
    }
  }
}

// Under the lock. Its voice is in the room, or on its way there.
static int loud(const struct talk *t) { return t->said.count > t->notes || (t->voice && now_ms() < t->voice + ROOM_MS); }
// Under the lock. With one port for both: its loudspeaker is in use, or just was.
static int port_taken(const Chrysty *p, const struct talk *t) {
  return CHRYSTY_ONE_PORT && !p->interrupts && (loud(t) || t->said.count || now_ms() < t->until + 100);
}
static void hush(struct talk *t) {
  const uint64_t soon = now_ms() + LEAD_MS;
  t->said.count = t->notes = 0;
  t->held = 0;
  if (t->voice > soon) t->voice = soon;
}

// 0 when nobody can talk with it, or somebody does. `at`: where its sound goes, when the Studio has said it.
static int begin_talk(Chrysty *p, const char *at) {
  struct talk *t = &p->talk;
  int begins;
  lock(p);
  if ((begins = p->talks && p->started && !t->on && !p->closing) != 0) {
    set(&t->at, at), set(&t->why, NULL);
    t->on = 1;
    t->over = t->pressed = t->ready = t->held = t->listens = 0;
    t->notes = 0;
    t->newest = t->stopped = 0;
    t->until = t->voice = 0;
    wake(&p->wake);
  }
  unlock(p);
  return begins;
}
void chrysty_talk(Chrysty *p) {
  int on, connected;
  lock(p);
  if ((on = p->talk.on) != 0) p->talk.pressed = 1;
  connected = p->welcomed;
  wake(&p->wake);
  unlock(p);
  if (on) return;
  if (!p->hears || !p->speaks) say(p, "nobody can talk with it yet: give it hears() and speaks()");
  else if (!connected) say(p, "it isn't connected yet: nobody can talk with it now");
  else begin_talk(p, NULL);
}

// The Studio: a feeling comes with its words, or there is a talk to join.
static void sense(ChrystyCall *call, void *data) {
  Chrysty *p = call->product;
  const char *feels = chrysty_text(call, "feels"), *at = chrysty_text(call, "at");
  size_t i;
  (void)data;
  lock(p);
  for (i = 0; i < sizeof FEELS / sizeof *FEELS; i++)
    if (!strcmp(feels, FEELS[i])) p->feels = (int)i;
  unlock(p);
  if (*at && !begin_talk(p, at)) chrysty_failed(call, "nobody can talk with it now");
}
// What the line hears of them, once all is said.
static void offer(Chrysty *p) {
  p->talks = p->hears && p->speaks;
  p->does = p->feels = 0;
  p->shown_does = p->shown_feels = -1;  // its face is there from the start
  if (!p->talks && !p->face && !p->draw) return;
  chrysty_can(p, "senses", !p->face && !p->draw ? "talks" : p->talks ? "talks, face" : "face", "at:text?, feels:text?", sense, NULL);
  chrysty_risky(p, "senses", 0);
  chrysty_moves(p, "senses", 0);
  chrysty_limit(p, "senses", 20);
}

// --- Its face, on its screen ---

// A face is a few strokes on a board of 120 by 90, in the middle of the screen, as big as it goes: ovals, boxes, lines,
// hearts and stars, for each feeling. Its maker designs it in the Studio, and the line sends it with the rules. Each stroke
// is a shape with corners, filled row by row with soft edges; the screen gets a few rows at a time, and only those that
// changed. Without a screen of yours, `face` still says what it does and how it feels.
enum { OVAL, BOX, LINE, HEART, STAR, BOARD_WIDE = 120, BOARD_HIGH = 90, STROKES = 40, CORNERS = 84, FRAME_MS = 40, DOTS = 4096 };
static const char FIRST_LOOK[] = 
  "{\"feels\":{\"neutral\":[[1,0,1,39,38,12,20,0,6],[1,1,1,81,38,12,20,0,6],[2,2,1,54,62,66,62,0,3]],\"happy\":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73"
  ".7,41.2,88.3,41.2,-12.4,4.6],[2,2,1,50,58,70,58,9,3]],\"laughing\":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[0,2,1,6"
  "0,60,25,24,0,0],[1,2,0,60,52,30,14,0,0]],\"loving\":[[3,0,2,39,38,22.4,22.4,0,0],[3,1,2,81,38,22.4,22.4,0,0],[2,2,1,50,58,70,58,9,3]],\"sad\":[[1,0,1,39,3"
  "8,12,20,0,6],[1,0,0,39,26.8,22.8,12.4,-18,0],[1,1,1,81,38,12,20,0,6],[1,1,0,81,26.8,22.8,12.4,18,0],[2,2,1,51,66,69,66,-8,3]],\"angry\":[[1,0,1,39,38,12"
  ",20,0,6],[1,0,0,39,26.8,22.8,12.4,18,0],[1,1,1,81,38,12,20,0,6],[1,1,0,81,26.8,22.8,12.4,-18,0],[2,2,1,52,63,68,63,-2,3]],\"surprised\":[[1,0,1,39,38,14"
  ".2,23.6,0,7.1],[1,1,1,81,38,14.2,23.6,0,7.1],[0,2,1,60,65,11,13,0,0],[0,2,0,60,65,5,7,0,0]],\"confused\":[[1,0,1,39,38,14.2,23.6,0,7.1],[1,1,1,81,38,12,"
  "20,0,6],[1,1,0,81,29.6,18,12.4,0,0],[2,2,1,50,63,60,63,-5,3],[2,2,1,60,63,70,63,5,3]],\"sleepy\":[[2,0,1,31.7,41.6,46.3,41.6,4.4,4.6],[2,1,1,73.7,41.6,8"
  "8.3,41.6,4.4,4.6],[2,2,1,56,62,64,62,0,3]],\"winking\":[[1,0,1,39,38,12,20,0,6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[2,2,1,50,58,70,58,9,3]]},\"inks\":["
  "\"101116\",\"a4f7e6\",\"ff8f9f\"]}";
struct stroke {
  int is, part;  // part: 0 the left eye, 1 the right one, 2 the mouth, 3 what is around them
  uint16_t ink;
  float at[7];   // a line: x, y, x2, y2, bend, wide; the others: x, y, wide, high, turn, round, and how thick an outline is
};
struct box { float left, top, right, bottom; };
struct drawn {
  struct stroke strokes[STROKES], mouth;
  int count, says, feels;
  struct box eyes[2], lips;
  uint16_t back;
  float scale, x, y;                       // from the board to the screen
  float shut, say, look[2];                // what moves: its blink, how far its mouth is open, where it looks
  float blink, change, next, glance[2];    // the seconds until the next one of them
  uint32_t dice;
};

static uint16_t color_of(const char *hex) {
  const long rgb = strtol(hex, NULL, 16);
  return (uint16_t)((rgb >> 8 & 0xF800) | (rgb >> 5 & 0x07E0) | (rgb >> 3 & 0x001F));
}
static float least(float a, float b) { return a < b ? a : b; }
static float most(float a, float b) { return a > b ? a : b; }
// The sine of a part of a circle (1: once around), and a root: close enough to draw with, and no library is needed.
static float wave(float round) {
  float x = round - (float)(int)round, y;
  if (x < 0) x += 1;
  x = x > 0.5f ? x * 2 - 2 : x * 2;
  y = 4 * x * (1 - (x < 0 ? -x : x));
  return 0.225f * (y * (y < 0 ? -y : y) - y) + y;
}
static float root(float square) {
  float x = square > 1 ? square : 1;
  int i;
  for (i = 0; i < 12; i++) x = (x + square / x) / 2;
  return x;
}
static float chance(struct drawn *d) {
  d->dice ^= d->dice << 13, d->dice ^= d->dice >> 17, d->dice ^= d->dice << 5;
  return (float)(d->dice >> 8) / 16777216.0f;
}

// The strokes of one feeling.
static void learn_face(struct drawn *d, const char *look, int feels) {
  const char *all = member(look, "feels"), *inks = member(look, "inks"), *one = next_one(member(all, FEELS[feels]), 1);
  const struct box none = {1e6f, 1e6f, -1e6f, -1e6f};
  int i;
  if (!one) one = next_one(member(all, FEELS[0]), 1);
  d->eyes[0] = d->eyes[1] = d->lips = none;
  d->count = 0;
  for (i = 0; i < 2; i++) {  // its background, then the color of its mouth when it has none
    const char *ink = next_one(inks, 1);
    char *hex = words_of(i && ink ? next_one(after(ink, 0), 0) : ink, 6);
    if (i) d->mouth.ink = color_of(hex);
    else d->back = color_of(hex);
    free(hex);
  }
  for (; one && d->count < STROKES; one = after(one, 0) ? next_one(after(one, 0), 0) : NULL) {
    struct stroke *s = &d->strokes[d->count];
    const char *number = next_one(one, 1), *ink = next_one(inks, 1);
    float n[10] = {0};
    struct box *around, b;
    char *hex;
    for (i = 0; i < 10 && number; i++) n[i] = (float)number_at(number, 0), number = after(number, 0) ? next_one(after(number, 0), 0) : NULL;
    if (i < 9 || n[0] < OVAL || n[0] > STAR || n[1] < 0 || n[1] > 3) continue;
    s->is = (int)n[0], s->part = (int)n[1];
    for (i = 0; i < 7; i++) s->at[i] = n[3 + i];
    for (i = (int)n[2]; i > 0 && ink; i--) ink = after(ink, 0) ? next_one(after(ink, 0), 0) : NULL;
    hex = words_of(ink, 6);
    s->ink = color_of(hex);
    free(hex);
    d->count++;
    if (s->part > 2 || n[2] < 1) continue;  // what is cut away doesn't count
    if (s->is == LINE) {
      const float half = s->at[5] / 2, bend = s->at[4] / 2;
      b.left = least(s->at[0], s->at[2]) - half, b.right = most(s->at[0], s->at[2]) + half;
      b.top = least(s->at[1], s->at[3]) + least(0, bend) - half, b.bottom = most(s->at[1], s->at[3]) + most(0, bend) + half;
    } else b.left = s->at[0] - s->at[2] / 2, b.right = s->at[0] + s->at[2] / 2, b.top = s->at[1] - s->at[3] / 2, b.bottom = s->at[1] + s->at[3] / 2;
    around = s->part == 2 ? &d->lips : &d->eyes[s->part];
    if (s->part == 2 && around->left > around->right) d->mouth.ink = s->ink;
    around->left = least(around->left, b.left), around->top = least(around->top, b.top);
    around->right = most(around->right, b.right), around->bottom = most(around->bottom, b.bottom);
  }
}

// The corners of an oval, a box, a heart or a star around the middle, once around. How many there are.
static int shape_of(int is, float w, float h, float round, float *to) {
  int count = 0, i, k;
  if (is == BOX) {
    round = most(0, least(round, least(w, h)));
    for (i = 0; i < 4; i++)
      for (k = 0; k < 7; k++, count++) {
        const float angle = (i + k / 6.0f) / 4;
        to[count * 2] = (i == 0 || i == 3 ? w - round : round - w) + wave(angle + 0.25f) * round;
        to[count * 2 + 1] = (i < 2 ? h - round : round - h) + wave(angle) * round;
      }
  } else if (is == STAR) {
    for (; count < 10; count++) to[count * 2] = wave(count / 10.0f) * w * (count % 2 ? 0.45f : 1), to[count * 2 + 1] = -wave(count / 10.0f + 0.25f) * w * (count % 2 ? 0.45f : 1);
  } else {
    for (; count < 40; count++) {
      const float t = count / 40.0f, a = wave(t), c = wave(t + 0.25f);
      to[count * 2] = is == OVAL ? c * w : a * a * a * w;
      to[count * 2 + 1] = is == OVAL ? a * h : -(13 * c - 5 * wave(2 * t + 0.25f) - 2 * wave(3 * t + 0.25f) - wave(4 * t + 0.25f)) / 16 * w - 0.12f * w;
    }
  }
  return count;
}

// The corners of a stroke, on the board. How many there are.
static int corners_of(const struct stroke *s, float *to) {
  const float w = s->at[2] / 2, h = s->at[3] / 2, wide = s->at[6];
  int count, i, k;
  if (s->is == LINE) {
    const float *at = s->at, half = at[5] / 2, middle[2] = {(at[0] + at[2]) / 2, (at[1] + at[3]) / 2 + at[4]};
    float side[2][13][2], along[2] = {1, 0};
    for (i = 0; i <= 12; i++) {
      const float t = i / 12.0f, u = 1 - t, dx = u * (middle[0] - at[0]) + t * (at[2] - middle[0]), dy = u * (middle[1] - at[1]) + t * (at[3] - middle[1]), long_ = root(dx * dx + dy * dy);
      const float x = u * u * at[0] + 2 * u * t * middle[0] + t * t * at[2], y = u * u * at[1] + 2 * u * t * middle[1] + t * t * at[3];
      if (long_ > 0.01f) along[0] = dx / long_, along[1] = dy / long_;
      side[0][i][0] = x - along[1] * half, side[0][i][1] = y + along[0] * half;
      side[1][i][0] = x + along[1] * half, side[1][i][1] = y - along[0] * half;
      // Its two ends are round.
      if (i == 0 || i == 12)
        for (k = 1; k < 8; k++) {
          const float c = wave(k / 16.0f + 0.25f), n = wave(k / 16.0f), way = i ? 1 : -1;
          float *corner = to + (i ? 13 + k - 1 : 33 + k - 1) * 2;
          corner[0] = x + way * half * (-along[1] * c + along[0] * n), corner[1] = y + way * half * (along[0] * c + along[1] * n);
        }
    }
    for (i = 0; i <= 12; i++) to[i * 2] = side[0][i][0], to[i * 2 + 1] = side[0][i][1], to[(20 + i) * 2] = side[1][12 - i][0], to[(20 + i) * 2 + 1] = side[1][12 - i][1];
    return 40;
  }
  count = shape_of(s->is, w, h, s->at[5], to);
  if (wide > 0) {
    // Only its outline: once around, over to the inside, and back around that the other way.
    float *in = to + (count + 1) * 2;
    to[count * 2] = to[0], to[count * 2 + 1] = to[1];
    shape_of(s->is, most(0, w - wide), most(0, h - wide), s->at[5] - wide, in);
    for (i = 1, k = count - 1; i < k; i++, k--) {
      const float x = in[i * 2], y = in[i * 2 + 1];
      in[i * 2] = in[k * 2], in[i * 2 + 1] = in[k * 2 + 1], in[k * 2] = x, in[k * 2 + 1] = y;
    }
    in[count * 2] = in[0], in[count * 2 + 1] = in[1];
    count = count * 2 + 2;
  }
  {
    const float turn = s->at[4] / 360, a = wave(turn), c = wave(turn + 0.25f);
    for (i = 0; i < count; i++) {
      const float x = to[i * 2], y = to[i * 2 + 1];
      to[i * 2] = s->at[0] + x * c - y * a, to[i * 2 + 1] = s->at[1] + x * a + y * c;
    }
  }
  return count;
}

// One stroke as it is now, on the screen: a blink closes an eye around its middle.
static int put_corners(const struct drawn *d, const struct stroke *s, float *to, float *top, float *bottom) {
  const int count = corners_of(s, to);
  const struct box *eye = s->part < 2 && d->eyes[s->part].left <= d->eyes[s->part].right ? &d->eyes[s->part] : NULL;
  int i;
  *top = 1e6f, *bottom = -1e6f;
  for (i = 0; i < count; i++) {
    float x = to[i * 2], y = to[i * 2 + 1];
    if (eye) {
      const float mx = (eye->left + eye->right) / 2, my = (eye->top + eye->bottom) / 2;
      x = mx + d->look[0] + (x - mx) * (1 + d->shut * 0.08f), y = my + d->look[1] + (y - my) * (1 - d->shut * 0.92f);
    }
    to[i * 2] = d->x + x * d->scale, y = to[i * 2 + 1] = d->y + y * d->scale;
    *top = least(*top, y), *bottom = most(*bottom, y);
  }
  return count;
}
// Its strokes now: while it speaks, its mouth is one that opens where the other one was.
static const struct stroke *stroke_now(struct drawn *d, int i) {
  if (i < d->count) return d->says && d->strokes[i].part == 2 ? NULL : &d->strokes[i];
  return d->says ? &d->mouth : NULL;
}

// Part of a row lies in the shape, from `a` to `b`: eight for a whole dot.
static void cover(unsigned char *row, int wide, float a, float b, int *from, int *to) {
  int first, last, i;
  if (a < 0) a = 0;
  if (b > wide) b = (float)wide;
  if (b <= a) return;
  first = (int)a, last = (int)b;
  if (first == last) row[first] = (unsigned char)(row[first] + (b - a) * 8 + 0.5f);
  else {
    row[first] = (unsigned char)(row[first] + (first + 1 - a) * 8 + 0.5f);
    for (i = first + 1; i < last; i++) row[i] = (unsigned char)(row[i] + 8);
    if (last < wide) row[last] = (unsigned char)(row[last] + (b - last) * 8 + 0.5f);
  }
  if (first < *from) *from = first;
  if (last >= *to) *to = last < wide ? last + 1 : wide;
}
static void fill(uint16_t *dots, unsigned char *row, int wide, const float *corners, int count, int y, uint16_t ink) {
  const uint32_t over = (ink | (uint32_t)ink << 16) & 0x07E0F81F;
  int from = wide, to = 0, i, k;
  for (k = 0; k < 4; k++) {  // four thin lines through each row: where they enter the shape, and where they leave it
    const float at = y + (k * 2 + 1) / 8.0f;
    float x[24];
    int way[24], n = 0, turns = 0;
    for (i = 0; i < count && n < 24; i++) {
      const float *a = corners + i * 2, *b = corners + (i + 1 < count ? i + 1 : 0) * 2;
      float here;
      int j;
      if ((a[1] <= at) == (b[1] <= at)) continue;
      here = a[0] + (at - a[1]) * (b[0] - a[0]) / (b[1] - a[1]);
      for (j = n++; j > 0 && x[j - 1] > here; j--) x[j] = x[j - 1], way[j] = way[j - 1];
      x[j] = here, way[j] = a[1] <= at ? 1 : -1;
    }
    for (i = 0; i + 1 < n; i++)
      if ((turns += way[i]) != 0) cover(row, wide, x[i], x[i + 1], &from, &to);
  }
  for (i = from; i < to; i++) {
    const uint32_t part = row[i] < 32 ? row[i] : 32, under = (dots[i] | (uint32_t)dots[i] << 16) & 0x07E0F81F, now = (under + ((over - under) * part >> 5)) & 0x07E0F81F;
    dots[i] = part > 31 ? ink : (uint16_t)(now | now >> 16);
    row[i] = 0;
  }
}

// How it moves by itself, `dt` seconds later: it blinks, looks around, looks up while it thinks, moves its mouth with its
// voice, and closes its eyes for a moment to feel something else. 1 when that feeling is to be drawn now.
static int live_on(struct drawn *d, float dt, int does, int feels, float loudness) {
  const float before = d->change, *to = d->glance;
  static const float up[2] = {5, -5}, straight[2] = {0, 0};
  float open = least(1, loudness * 8), closing;
  int other = 0, i;
  if (d->feels != feels && d->change <= 0) d->change = 0.24f;
  d->change = most(0, d->change - dt);
  if (before > 0.12f && d->change <= 0.12f) other = 1;
  if ((d->blink -= dt) < -0.16f) d->blink = 1.8f + chance(d) * 4;
  if ((d->next -= dt) < 0) {
    d->next = 1.6f + chance(d) * 4;
    d->glance[0] = d->glance[1] = 0;
    if (chance(d) > 0.45f) d->glance[0] = (chance(d) - 0.5f) * 9, d->glance[1] = (chance(d) - 0.5f) * 4;
  }
  if (does != IDLE) to = does == THINKING ? up : straight;
  for (i = 0; i < 2; i++) d->look[i] += (to[i] - d->look[i]) * dt / (dt + 0.09f);
  d->say += (open - d->say) * dt / (dt + 0.045f);
  closing = d->change > 0 ? wave(d->change / 0.48f) : 0;
  d->shut = most(closing, d->blink < 0 ? wave(-d->blink / 0.32f) : 0);
  return other;
}

THREAD(drawing) {
  Chrysty *p = (Chrysty *)given;
  const int wide = p->screen_wide, high = p->screen_high, rows = DOTS / wide < 1 ? 1 : DOTS / wide > high ? high : DOTS / wide;
  struct drawn *d = (struct drawn *)need(calloc(1, sizeof *d));
  uint16_t *dots = (uint16_t *)need(malloc((size_t)wide * rows * sizeof *dots));
  unsigned char *row = (unsigned char *)need(calloc((size_t)wide + 1, 1));
  float *corners = (float *)need(malloc(CORNERS * 2 * sizeof *corners)), last[4] = {-1, 0, 0, 0};
  char *look = NULL;
  int all = 1, from_before = 0, to_before = 0;
  uint64_t before = now_ms();
  lock(p);
  p->draw_thread = this_thread();
  unlock(p);
  d->scale = least(wide / (float)BOARD_WIDE, high / (float)BOARD_HIGH);
  d->x = (wide - BOARD_WIDE * d->scale) / 2, d->y = (high - BOARD_HIGH * d->scale) / 2;
  d->blink = 2, d->next = 3;
  randomly((unsigned char *)&d->dice, sizeof d->dice);
  d->dice |= 1;
  while (!leaving(p)) {
    const uint64_t now = now_ms();
    int does, feels, from = high, to = 0, y, i;
    float loudness, top, bottom;
    lock(p);
    does = p->does, feels = p->feels;
    loudness = does == SPEAKING && now < p->loud_at + 150 ? p->loudness : 0;
    if (all || p->look_new) {
      free(look);
      look = p->look_is ? copy(p->look_is, MESSAGE_MOST) : NULL;
      p->look_new = 0, all = 1;
    }
    unlock(p);
    if (live_on(d, least((now - before) / 1000.0f, 0.2f), does, feels, loudness) || all) {
      d->feels = feels;
      learn_face(d, look ? look : FIRST_LOOK, feels);
    }
    before = now;
    d->says = d->say > 0.04f && d->lips.left <= d->lips.right;
    if (d->says) {
      const float w = most(13, least(34, (d->lips.right - d->lips.left) * 0.72f));
      d->mouth.is = OVAL, d->mouth.part = 2;
      d->mouth.at[0] = (d->lips.left + d->lips.right) / 2, d->mouth.at[1] = (d->lips.top + d->lips.bottom) / 2;
      d->mouth.at[2] = w * (1 + d->say * 0.2f), d->mouth.at[3] = 3 + d->say * most(15, w * 0.9f), d->mouth.at[4] = 0;
    }
    // Nothing moved: the screen keeps what it shows.
    if (!all && d->shut == last[0] && (d->says ? d->say : 0) == last[1] && (d->look[0] - last[2]) * (d->look[0] - last[2]) + (d->look[1] - last[3]) * (d->look[1] - last[3]) < 0.01f) {
      pause_ms(FRAME_MS / 2);
      continue;
    }
    last[0] = d->shut, last[1] = d->says ? d->say : 0, last[2] = d->look[0], last[3] = d->look[1];
    for (i = 0; i <= d->count; i++) {
      const struct stroke *s = stroke_now(d, i);
      if (!s) continue;
      put_corners(d, s, corners, &top, &bottom);
      if (top < from) from = (int)most(0, top - 1);
      if (bottom > to) to = (int)least((float)high, bottom + 2);
    }
    y = all ? 0 : from < from_before ? from : from_before;
    i = all ? high : to > to_before ? to : to_before;
    from_before = from, to_before = to, all = 0;
    for (to = i; y < to && !leaving(p); y += rows) {
      const int here = to - y < rows ? to - y : rows;
      for (i = 0; i < wide * here; i++) dots[i] = d->back;
      for (i = 0; i <= d->count; i++) {
        const struct stroke *s = stroke_now(d, i);
        int count, r;
        if (!s) continue;
        count = put_corners(d, s, corners, &top, &bottom);
        for (r = 0; r < here; r++)
          if (y + r + 1 > top && y + r < bottom) fill(dots + r * wide, row, wide, corners, count, y + r, s->ink);
      }
      p->draw(dots, y, here, p->draw_data);
    }
    {
      const int took = (int)(now_ms() - now);
      pause_ms(took + 8 < FRAME_MS ? FRAME_MS - took : 8);
    }
  }
  free(d), free(dots), free(row), free(corners), free(look);
  THREAD_END;
}

#if !defined(ESP_PLATFORM)
// What this computer has, through a program that is there already: arecord and aplay on Linux, sox, rpicam-jpeg, ffmpeg.
#if defined(_WIN32)
#define popen _popen
#define pclose _pclose
#define TO_READ "rb"
#define TO_WRITE "wb"
#define NOWHERE "NUL"
#define QUOTE "\""
#define ITS_SOUND "waveaudio"
#define FOR_SOUND "install SoX"
#define FOR_PHOTOS "install FFmpeg"
#else
#define TO_READ "r"
#define TO_WRITE "w"
#define NOWHERE "/dev/null"
#define QUOTE "'"
#if defined(__APPLE__)
#define ITS_SOUND "coreaudio"
#define FOR_SOUND "brew install sox"
#define FOR_PHOTOS "brew install ffmpeg"
#else
#define ITS_SOUND "alsa"
#define FOR_SOUND "sudo apt install alsa-utils"
#define FOR_PHOTOS "sudo apt install ffmpeg"
#endif
#endif
static int there_is(const char *program) {
#if defined(_WIN32)
  char path[MAX_PATH];
  return SearchPathA(NULL, program, ".exe", sizeof path, path, NULL) != 0;
#else
  char *all = setting("PATH"), *at = all, path[1024];
  int found = 0;
  while (at && *at && !found) {
    const size_t length = strcspn(at, ":");
    snprintf(path, sizeof path, "%.*s/%s", (int)length, at, program);
    found = !access(path, X_OK);
    at += length + (at[length] == ':');
  }
  free(all);
  return found;
#endif
}
static int is_a(const char *name, const char *end) {
  const size_t length = name ? strlen(name) : 0, most = strlen(end);
  size_t i;
  for (i = 0; i < most && length > most && (name[length - most + i] | 32) == end[i]; i++) {}
  return i == most;
}

// A WAV file in the place of a microphone: it is read to where its sound begins. 0: it is another kind of file.
static int find_its_sound(FILE *file) {
  unsigned char in[16];
  int right = 0;
  if (fread(in, 1, 12, file) != 12 || memcmp(in, "RIFF", 4)) return 0;
  while (fread(in, 1, 8, file) == 8) {
    long size = (long)(in[4] | in[5] << 8 | in[6] << 16 | (unsigned long)in[7] << 24);
    if (!memcmp(in, "data", 4)) return right;
    if (!memcmp(in, "fmt ", 4) && size >= 16 && fread(in, 1, 16, file) == 16) {
      right = in[2] == 1 && (in[4] | in[5] << 8 | in[6] << 16) == SOUND_RATE && in[14] == 16;
      size -= 16;
    }
    if (fseek(file, size + size % 2, SEEK_CUR)) return 0;
  }
  return 0;
}
// One in the place of a loudspeaker: it keeps what was said. `length`: how much of it there is, in bytes.
static void begin_its_sound(FILE *file, unsigned long length) {
  static const unsigned char rest[] = {'W', 'A', 'V', 'E', 'f', 'm', 't', ' ', 16, 0, 0, 0, 1, 0, 1, 0,
                                       SOUND_RATE & 255, SOUND_RATE >> 8, 0, 0, (SOUND_RATE * 2) & 255, (SOUND_RATE * 2) >> 8, 0, 0,
                                       2, 0, 16, 0, 'd', 'a', 't', 'a'};
  const unsigned long whole = length + 36;
  int i;
  fseek(file, 0, SEEK_SET);
  fwrite("RIFF", 1, 4, file);
  for (i = 0; i < 32; i += 8) fputc((int)(whole >> i & 255), file);
  fwrite(rest, 1, sizeof rest, file);
  for (i = 0; i < 32; i += 8) fputc((int)(length >> i & 255), file);
  fseek(file, 0, SEEK_END);
}
// One word of a command, whatever stands in it.
static void put_word(text *to, const char *word) {
  put(to, QUOTE);
  for (; *word; word++) {
    if (*word != *QUOTE) put_bytes(to, word, 1);
    else if (*word == '\'') put(to, "'\\''");
  }
  put(to, QUOTE " ");
}
static FILE *open_sound(const char *name, int to_play) {
  text ask = NEW;
  FILE *program = NULL;
  if (is_a(name, ".wav")) {
    if ((program = open_file(name, to_play)) != NULL && to_play) begin_its_sound(program, 0);
    return program;
  }
#if defined(__linux__)
  if (there_is(to_play ? "aplay" : "arecord")) {
    // As they are, those that play wait for half a second of sound before they begin: not these.
    put(&ask, to_play ? "aplay -R 1" : "arecord"), put(&ask, " -q -t raw -f S16_LE -r 16000 -c 1 -F 20000 ");
    if (name) put(&ask, "-D "), put_word(&ask, name);
  }
#endif
  if (!ask.data && there_is("sox")) {
    put(&ask, to_play ? "sox -q --buffer 2048 " : "sox -q --buffer 4096 ");
    if (to_play) put(&ask, "-t raw -r 16000 -e signed -b 16 -c 1 - ");
    put(&ask, "-t " ITS_SOUND " "), put_word(&ask, name ? name : "default");
    if (!to_play) put(&ask, "-t raw -r 16000 -e signed -b 16 -c 1 - ");
  }
  if (ask.data) put(&ask, "2>" NOWHERE), program = popen(ask.data, to_play ? TO_WRITE : TO_READ);
  free(ask.data);
  return program;
}
static void own_photo(ChrystyCall *call) {
  const char *name = call->product->camera ? call->product->camera : "";
  const int is_file = is_a(name, ".jpg") || is_a(name, ".jpeg") || is_a(name, ".png") || is_a(name, ".webp");
  text ask = NEW, photo = NEW;
  FILE *from;
  char piece[4096];
  size_t got;
  if (is_file) from = open_file(name, 0);
  else {
#if defined(__linux__)
    if ((!*name || !strcmp(name, "pi")) && there_is("rpicam-jpeg")) put(&ask, "rpicam-jpeg -n -t 500 --width 1024 --height 768 -o - ");
#endif
#if defined(_WIN32)
    if (!*name) {
      chrysty_failed(call, "it needs the name of your camera, once: set CHRYSTY_CAMERA to it. Or give sees your own function");
      return;
    }
#endif
    if (!ask.data && there_is("ffmpeg")) {
      put(&ask, "ffmpeg -hide_banner -loglevel error ");
#if defined(_WIN32)
      put(&ask, "-f dshow -i \"video="), put(&ask, name), put(&ask, "\" ");
#elif defined(__APPLE__)
      put(&ask, "-f avfoundation -framerate 30 -i "), put_word(&ask, *name ? name : "0");
#else
      put(&ask, "-f v4l2 -i "), put(&ask, *name >= '0' && *name <= '9' ? "/dev/video" : ""), put_word(&ask, *name ? name : "/dev/video0");
#endif
      put(&ask, "-ss 0.5 -frames:v 1 -vf scale=1024:-2 -f image2pipe -c:v mjpeg - ");
    }
    if (!ask.data) {
      chrysty_failed(call, "this computer has no program for its camera (" FOR_PHOTOS "). Or give sees your own function");
      return;
    }
    put(&ask, "2>" NOWHERE);
    from = popen(ask.data, TO_READ);
  }
  while (from && photo.length <= PHOTO_MOST && (got = fread(piece, 1, sizeof piece, from)) > 0) put_bytes(&photo, piece, got);
  if (from && is_file) fclose(from);
  else if (from) pclose(from);
  chrysty_photo(call, photo.data, photo.length);
  free(ask.data);
  free(photo.data);
}
#endif

// Your microphone: read on a thread of its own, so that nothing of what they say is lost while the network is slow.
THREAD(ears) {
  Chrysty *p = (Chrysty *)given;
  struct talk *t = &p->talk;
  int16_t piece[SOUND_PIECE];
  uint64_t came = now_ms();
  const char *why = NULL;
  int on = 1;
#if !defined(ESP_PLATFORM)
  const int file = !p->listen && is_a(p->microphone, ".wav");
  uint64_t next = now_ms();
  FILE *from = p->listen ? NULL : open_sound(p->microphone, 0);
  if (!p->listen && !from) why = file ? "the file for its microphone isn't there" : "this computer has no program for its microphone (" FOR_SOUND "). Or give hears your own function";
  if (from && file && !find_its_sound(from)) why = "the file for its microphone is no WAV with 16,000 samples a second, of 16 bits, in one channel";
#endif
  lock(p);
  t->ears_thread = this_thread();
  unlock(p);
  while (on && !why) {
    size_t got = 0;
    lock(p);
    t->listens = !port_taken(p, t);
    unlock(p);
    if (!t->listens) memset(piece, 0, sizeof piece), pause_ms(1000 * SOUND_PIECE / SOUND_RATE), got = SOUND_PIECE;
    else if (p->listen) got = p->listen(piece, SOUND_PIECE, p->listen_data);
#if !defined(ESP_PLATFORM)
    else {
      got = fread(piece, sizeof *piece, SOUND_PIECE, from);
      if (file) {
        // At the pace it was spoken, then silence.
        for (; got < SOUND_PIECE; got++) piece[got] = 0;
        for (next += 1000 * SOUND_PIECE / SOUND_RATE; now_ms() < next;) pause_ms(2);
      } else if (!got) why = "its microphone gives no sound", pause_ms(100);  // it may be that the program is just closing
    }
#endif
    if (got > SOUND_PIECE) got = SOUND_PIECE;
    if (got) came = now_ms();
    else if (now_ms() - came > NO_SOUND_MS) why = "its microphone gives no sound";
    else pause_ms(5);
    lock(p);
    t->listens = 0;
    on = !t->over && !p->closing;
    if (got && t->ready) {
      // Nothing here takes its own voice out of what it hears: it doesn't listen while it speaks.
      if (loud(t) && !p->interrupts) memset(piece, 0, got * sizeof *piece);
      if (t->heard.room - t->heard.count < got) t->heard.from = (t->heard.from + got) % t->heard.room, t->heard.count -= got;
      put_sound(&t->heard, piece, got);
    }
    unlock(p);
  }
#if !defined(ESP_PLATFORM)
  if (from) (void)(file ? fclose(from) : pclose(from));
#endif
  lock(p);
  t->listens = 0;
  unlock(p);
  if (why && on) {
    say(p, "it can't hear: %s", why);
    lock(p);
    t->over = 1;
    unlock(p);
  }
  THREAD_END;
}

// Your loudspeaker, on one of its own too.
THREAD(mouth) {
  Chrysty *p = (Chrysty *)given;
  struct talk *t = &p->talk;
  int16_t piece[SOUND_PIECE];
#if !defined(ESP_PLATFORM)
  const int file = !p->play && is_a(p->speaker, ".wav");
  unsigned long said = 0;
  uint64_t fed = 0;  // when the program that plays last got something, until that has its silence after it
  FILE *to = p->play ? NULL : open_sound(p->speaker, 1);
  if (!p->play && !to) say(p, "it can't speak: this computer has no program for its loudspeaker (" FOR_SOUND "). Or give speaks your own function");
#if !defined(_WIN32)
  {
    sigset_t gone;  // a loudspeaker that was taken away ends no program
    sigemptyset(&gone);
    sigaddset(&gone, SIGPIPE);
    pthread_sigmask(SIG_BLOCK, &gone, NULL);
  }
#endif
#endif
  lock(p);
  t->mouth_thread = this_thread();
  for (;;) {
    uint64_t now;
    size_t count;
    while (!t->over && !p->closing && (t->held || !t->said.count)) {
#if !defined(ESP_PLATFORM)
      if (fed) {
        // Nothing comes after it? What the program still keeps is heard too.
        now = now_ms();
        count = now >= fed + 60 && now + 150 >= t->until ? TAIL / SOUND_PIECE + 1 : 0;
        unlock(p);
        if (count) fed = 0, memset(piece, 0, sizeof piece);
        else pause_ms(5);
        for (; count; count--) fwrite(piece, sizeof *piece, SOUND_PIECE, to);
        fflush(to);
        lock(p);
        continue;
      }
#endif
      wait_wake(&p->wake, &p->lock);
    }
    if (p->closing || !t->said.count || (t->over && t->pressed)) break;
    now = now_ms();
    if (t->until > now + LEAD_MS || (CHRYSTY_ONE_PORT && !p->interrupts && t->listens)) {
      unlock(p);
      pause_ms(5);
      lock(p);
      continue;
    }
    count = take_sound(&t->said, piece, SOUND_PIECE);
    t->until = (t->until > now ? t->until : now) + count * 1000 / SOUND_RATE;
    if (t->notes) t->notes -= t->notes < count ? t->notes : count;
    else {
      t->voice = t->until;
      if (!t->over) shows(p, SPEAKING);
    }
    if (p->draw) {
      long sum = 0;
      size_t i;
      for (i = 0; i < count; i++) sum += piece[i] < 0 ? -(long)piece[i] : piece[i];
      p->loudness = count ? (float)sum / (float)count / 32768 : 0, p->loud_at = now;
    }
    unlock(p);
    if (p->play) p->play(piece, count, p->play_data);
#if !defined(ESP_PLATFORM)
    else if (to) {
      said += (unsigned long)fwrite(piece, sizeof *piece, count, to) * 2;
      if (file) begin_its_sound(to, said);
      else fed = now;
      fflush(to);
    }
#endif
    lock(p);
  }
  unlock(p);
#if !defined(ESP_PLATFORM)
  if (to) (void)(file ? fclose(to) : pclose(to));
#endif
  THREAD_END;
}

static const char *in_words(const char *why) {
  static const char *const whys[][2] = {
    {"consent", "children use it, and their grown-up hasn't agreed yet, in its maker's app"}, {"no_voice", "no voice is ready right now"},
    {"month_limit", "the most for this month is reached"}, {"day_limit", "the most for today is reached"},
    {"maker_limit", "its maker's AI money is used up: they add some in the Studio, under Account"}, {"busy", "too many talks at once: try again in a moment"},
    {"too_soon", "one moment: the last one has just ended"}, {"no_live", "the line is an older one"}, {"try_later", "the Studio doesn't answer"}};
  size_t i;
  for (i = 0; i < sizeof whys / sizeof *whys; i++)
    if (!strcmp(why, whys[i][0])) return whys[i][1];
  return NULL;
}

// Asks the line where the sound goes: it knows whose product this is, and asks its Studio. 0: there is no talk.
static int find_talk(Chrysty *p) {
  struct talk *t = &p->talk;
  char why[60] = "";
  int again;
  for (again = 2;; again--) {
    const uint64_t until = now_ms() + WHERE_MS;
    unsigned char luck[16];
    text words = NEW;
    int i, found = 0, gone = 0;
    randomly(luck, sizeof luck);
    luck[6] = (unsigned char)((luck[6] & 15) | 64), luck[8] = (unsigned char)((luck[8] & 63) | 128);
    lock(p);
    for (i = 0; i < 16; i++) snprintf(t->id + strlen(i ? t->id : strcpy(t->id, "")), 4, i == 4 || i == 6 || i == 8 || i == 10 ? "-%02x" : "%02x", luck[i]);
    set(&t->why, NULL);
    put(&words, "{\"t\":\"live?\",\"id\":\""), put(&words, t->id), put(&words, "\"}");
    leave(&p->outbox, words.data);
    unlock(p);
    while (!found && !gone && !*why && now_ms() < until) {
      pause_ms(10);
      lock(p);
      found = t->at != NULL, gone = t->pressed || p->closing;
      if (t->why) snprintf(why, sizeof why, "%s", t->why);
      unlock(p);
    }
    if (found || gone) return found && !gone;
    if (!*why) strcpy(why, "try_later");
    if (strcmp(why, "too_soon") || !again) break;
    *why = 0;
    pause_ms(AGAIN_MS);  // its button was pressed again at once: a moment later, it may
  }
  say(p, "no talk: %s", in_words(why) ? in_words(why) : why);
  return 0;
}

static int is_here(const char *host) { return !strcmp(host, "127.0.0.1") || !strcmp(host, "localhost"); }
// The Studio on "this computer" is another one for a robot: then its sound goes where its line goes. On the Studio's own
// computer, or at the end of a tunnel: where this program finds the Studio.
static void way_there(Chrysty *p, double ahead, text *address, text *path) {
  const char *at = p->talk.at, *begins = strstr(at, "://"), *slash = begins ? strchr(begins + 3, '/') : NULL;
  struct address its, line;
  char *way = NULL;
  if (read_address(at, &its) && is_here(its.host)) {
    lock(p);
    way = copy(p->key_line ? p->key_line : "", 1000);
    unlock(p);
    if (!read_address(way, &line) || is_here(line.host)) {
      free(way);
      way = NULL;
#if !defined(ESP_PLATFORM)
      way = setting("CHRYSTY_STUDIO");
#endif
    }
  }
  if (way) put(address, way);
  else put_bytes(address, at, slash ? (size_t)(slash - at) : strlen(at));
  free(way);
  put(path, slash ? slash : "/"), put(path, "?rate=16000&ahead="), put_number(path, ahead);
}

static void talk_news(Chrysty *p, const char *message) {
  struct talk *t = &p->talk;
  char *kind, *why;
  const char *words = NULL;
  if (!after(message, 0)) return;
  kind = words_of(member(message, "t"), 20), why = words_of(member(message, "why"), 60);
  lock(p);
  if (!strcmp(kind, "ready") && !t->ready) {
    t->ready = 1;
    chime(t, 1);
    t->notes = t->said.count;
    shows(p, LISTENING);
  } else if (!strcmp(kind, "you")) shows(p, THINKING);
  else if (!strcmp(kind, "hold")) t->held = 1, shows(p, LISTENING);
  else if (!strcmp(kind, "on")) t->held = 0;
  else if (!strcmp(kind, "cut")) hush(t), shows(p, LISTENING);
  else if (!strcmp(kind, "over")) t->over = 1, words = in_words(why);
  wake(&p->wake);
  unlock(p);
  if (words) say(p, "the talk is over: %s", words);
  free(kind);
  free(why);
}

// It is open: until somebody ends it.
static void carry_talk(Chrysty *p) {
  static const char BYE[] = "{\"t\":\"bye\"}", CUT[] = "{\"t\":\"cut\"}";
  struct talk *t = &p->talk;
  struct ws *ws = &t->ws;
  int16_t piece[SOUND_MESSAGE];
  int over = 0, hears = start_thread(&t->ears, ears, p, EARS_STACK), speaks = start_thread(&t->mouth, mouth, p, EARS_STACK);
  if (!hears || !speaks) {
    say(p, "no talk: there is not enough memory left");
    lock(p);
    t->over = 1;
    unlock(p);
  }
  while (!over) {
    const char *tell = NULL;
    size_t count = 1;
    int got;
    lock(p);
    if (t->over || p->closing) over = 1, tell = BYE;
    else if (t->pressed) {
      t->pressed = 0;
      if (loud(t)) hush(t), t->stopped = t->newest, shows(p, LISTENING), tell = CUT;
      else over = 1, tell = BYE;
    } else if ((p->does == SPEAKING && !loud(t)) || (p->does == THINKING && now_ms() - p->since > THINKS_MS)) shows(p, LISTENING);
    unlock(p);
    if (tell) send_frame(p, ws, 1, tell, strlen(tell), 1000);
    if (over) break;
    ready(ws->wire.at, 0, 10);
    while ((got = read_message(p, ws)) > 0) {
      if (ws->binary) {
        // Which sentence it is of, and its rate, come first: 8 bytes. (Samples as every computer and chip here keeps them.)
        lock(p);
        if (ws->message.length > 8) {
          uint32_t sentence;
          memcpy(&sentence, ws->message.data, sizeof sentence);
          if (sentence > t->newest) t->newest = sentence;
          // Of one that was stopped, this was still on its way.
          if (sentence > t->stopped) put_sound(&t->said, (const int16_t *)(const void *)(ws->message.data + 8), (ws->message.length - 8) / 2);
        }
        wake(&p->wake);
        unlock(p);
      } else {
        put_bytes(&ws->message, "", 0);
        talk_news(p, ws->message.data);
      }
    }
    while (got >= 0 && count) {
      lock(p);
      count = t->heard.count < SOUND_PIECE ? 0 : take_sound(&t->heard, piece, SOUND_MESSAGE);
      unlock(p);
      if (count && !send_frame(p, ws, 2, (const char *)piece, count * sizeof *piece, 5000)) got = -1;
    }
    if (got < 0) {
      lock(p);
      over = t->over || p->closing;
      t->over = 1;
      unlock(p);
      if (!over) say(p, "the talk was cut: the connection was lost");
      over = 1;
    }
  }
  // Its last words are heard to their end, then the two notes that say it no longer listens.
  lock(p);
  t->over = 1;
  t->held = 0;
  if (t->ready) chime(t, 0);
  shows(p, IDLE);
  wake(&p->wake);
  unlock(p);
  if (speaks) end_thread(t->mouth);
  if (hears) end_thread(t->ears);
}

static void one_talk(Chrysty *p) {
  struct talk *t = &p->talk;
  text address = NEW, path = NEW;
  double ahead = 2;
  if (!t->at && !find_talk(p)) return;
#if defined(ESP_PLATFORM)
  if (heap_caps_get_free_size(MALLOC_CAP_SPIRAM) < 200000) ahead = 0.6;  // no memory but its own: a second of sound, in all
#endif
  t->said.room = (size_t)((ahead + 0.4) * SOUND_RATE), t->heard.room = SOUND_RATE / (ahead < 1 ? 4 : 1);
  t->said.data = (int16_t *)malloc(t->said.room * sizeof *t->said.data), t->heard.data = (int16_t *)malloc(t->heard.room * sizeof *t->heard.data);
  if (!t->said.data || !t->heard.data) say(p, "no talk: there is not enough memory left");
  else {
    way_there(p, ahead, &address, &path);
    if (open_ws(p, &t->ws, address.data, path.data, NULL, NULL) == 101) carry_talk(p);
    else if (!leaving(p)) say(p, "no talk: its sound doesn't reach the Studio at %s", address.data);
    close_ws(&t->ws);
  }
  lock(p);
  free(t->said.data), free(t->heard.data);
  memset(&t->said, 0, sizeof t->said), memset(&t->heard, 0, sizeof t->heard);
  unlock(p);
  free(address.data);
  free(path.data);
}

THREAD(talking) {
  Chrysty *p = (Chrysty *)given;
  lock(p);
  p->talk.its_thread = this_thread();
  for (;;) {
    while (!p->talk.on && !p->closing) wait_wake(&p->wake, &p->lock);
    if (p->closing) break;
    unlock(p);
    one_talk(p);
    lock(p);
    shows(p, IDLE);
    set(&p->talk.at, NULL);
    p->talk.on = 0;
    p->talk.ears_thread = p->talk.mouth_thread = 0;
  }
  unlock(p);
  THREAD_END;
}

// --- The line ---

// ,"values":{"drink":["espresso","latte"]}
static void put_values(text *to, const struct can *can) {
  const char *one, *before = ",\"values\":{";
  size_t length;
  int i;
  for (i = 0; i < can->count; i++) {
    const char *some = can->one_of[i], *comma = "";
    if (!some) continue;
    put(to, before), put_quoted(to, can->args[i]), put(to, ":["), before = ",";
    while ((one = next_of(&some, &length))) {
      text its = NEW;
      put_bytes(&its, one, length);
      put(to, comma), put_quoted(to, its.data), comma = ",";
      free(its.data);
    }
    put(to, "]");
  }
  if (*before && !before[1]) put(to, "}");
}
static char *hello(Chrysty *p, int moving) {
  text to = NEW;
  int i, j, first = 1;
  put(&to, "{\"t\":\"hello\",\"v\":1,\"lib\":\""), put(&to, p->language), put(&to, "/" CHRYSTY_VERSION "\",\"name\":");
  put_quoted(&to, *p->name ? p->name : "Product"), put(&to, ",\"about\":"), put_quoted(&to, p->about);
  put(&to, ",\"beat\":"), put_number(&to, PING_IDLE_MS), put(&to, moving ? ",\"moving\":true" : ",\"moving\":false");
  put(&to, ",\"commands\":[");
  for (i = 0; i < p->can_count; i++) {
    struct can *can = &p->cans[i];
    put(&to, i ? ",{\"name\":" : "{\"name\":"), put_quoted(&to, can->name), put(&to, ",\"about\":"), put_quoted(&to, can->about);
    put(&to, ",\"args\":[");
    for (j = 0; j < can->count; j++) put(&to, j ? "," : ""), put_quoted(&to, can->args[j]);
    put(&to, "],\"kinds\":[");
    for (j = 0; j < can->count; j++) put(&to, j ? "," : ""), put_quoted(&to, can->kinds[j]);
    put(&to, "]"), put_values(&to, can);
    put(&to, can->risky < 0 ? ",\"risky\":null" : can->risky ? ",\"risky\":true" : ",\"risky\":false");
    put(&to, can->moves ? ",\"moves\":true" : ",\"moves\":false");
    if (can->seconds) put(&to, ",\"limit\":"), put_number(&to, can->seconds);
    put(&to, "}");
  }
  put(&to, "],\"readings\":[");
  lock(p);
  for (i = 0; i < p->read_count; i++) {
    if (!p->reads[i].about) continue;
    put(&to, first ? "{\"name\":" : ",{\"name\":"), put_quoted(&to, p->reads[i].name), put(&to, ",\"about\":"), put_quoted(&to, p->reads[i].about);
    put(&to, ",\"unit\":\"\",\"health\":false}");
    first = 0;
  }
  unlock(p);
  put(&to, "],\"events\":[");
  for (i = 0; i < p->tell_count; i++) {
    put(&to, i ? ",{\"name\":" : "{\"name\":"), put_quoted(&to, p->tells[i].name), put(&to, ",\"about\":"), put_quoted(&to, p->tells[i].about), put(&to, "}");
  }
  put(&to, p->talks ? "],\"live\":true}" : "]}");
  return to.data;
}

// "Go to the kitchen": it waits for its turn.
static void asked(Chrysty *p, const char *message) {
  char *id = words_of(member(message, "id"), 40), *name = words_of(member(message, "name"), 100);
  struct can *can = find_can(p, name);
  ChrystyCall *call = can ? new_call(p, can, id, member(message, "args"), number_at(member(message, "limit"), 0)) : NULL;
  text words = NEW;
  put(&words, "{\"t\":\"ack\",\"id\":"), put_quoted(&words, id), put(&words, "}");
  send_words(p, words.data);
  free(words.data);
  free(name);
  lock(p);
  if (call && put_in_line(p, call)) call = NULL;
  else leave_done(p, id, 0, 0, can ? "busy" : "unknown_command");
  unlock(p);
  if (call) forget_call(call);
  free(id);
}

// One message from the line. Returns its close code when it says goodbye, else 0.
static int hear(Chrysty *p, const char *message) {
  char *kind;
  int code = 0, i;
  if (!strcmp(message, "pong") || !after(message, 0)) return 0;
  kind = words_of(member(message, "t"), 20);
  if (!strcmp(kind, "do")) asked(p, message);
  else if (!strcmp(kind, "stop")) stop_now(p, "stop");
  else if (!strcmp(kind, "live")) {
    char *id = words_of(member(message, "id"), 60), *state = words_of(member(message, "state"), 20), *at = words_of(member(message, "url"), 900), *why = words_of(member(message, "why"), 60);
    lock(p);
    if (!strcmp(id, p->talk.id)) !strcmp(state, "ready") && *at ? set(&p->talk.at, at) : set(&p->talk.why, *why ? why : "try_later");
    unlock(p);
    free(id), free(state), free(at), free(why);
  }
  else if (!strcmp(kind, "rules")) {
    char *path = rules_file(p);
    learn_rules(p, message);
    if (!write_file(path, message)) say(p, "its rules can't be kept in %s", path);
    free(path);
    if (p->wires && member(message, "wires")) {
      char *wires = words_of(member(message, "wires"), 8000);
      p->wires(wires, p->wires_data);
      free(wires);
    }
  } else if (!strcmp(kind, "unclaimed")) {
    char *path = rules_file(p);
    // What the last one made it do by itself is theirs, and so is what it had to tell.
    learn_rules(p, NULL);
    remove_file(path);
    free(path);
    lock(p);
    p->unclaimed = 1;
    while (p->events) free(take(&p->events));
    p->event_count = 0;
    unlock(p);
    p->wait = 500;
    set(&p->trouble, NULL);
    say(p, p->claim ? "nobody has it yet. Its code, for whoever does: %s" : "nobody has it yet%s", p->claim ? p->claim : "");
    if (p->claim) show(p, p->claim);
  } else if (!strcmp(kind, "key")) {
    // Its owner's time has a key of its own: whoever read the old one before opens nothing with it.
    char *key = words_of(member(message, "key"), 300);
    if (*key) {
      lock(p);
      set(&p->next, key);
      unlock(p);
      write_key(p);
      code = NEW_KEY;
    }
    free(key);
  }
  else if (!strcmp(kind, "welcome") || !strcmp(kind, "name")) {
    char *name = words_of(member(message, "name"), 100);
    int first = *kind == 'w';
    lock(p);
    if (*name) p->name = keep(p, name), name = NULL;
    if (first) {
      p->unclaimed = 0;
      p->welcomed = p->look_all = 1;
      for (i = 0; i < p->read_count; i++) p->reads[i].unsent = p->reads[i].known;
    }
    unlock(p);
    free(name);
    if (first) {
      p->wait = 500;
      p->tokens = MESSAGES_PER_SECOND;
      p->tokens_at = now_ms();
      set(&p->trouble, NULL);
      if (p->with_next) next_key(p, 1);
      if (p->claim) show(p, NULL);
      say(p, "connected as %s", chrysty_name(p));
#if !defined(ESP_PLATFORM)
      if (!p->keys && p->interruptible && p->talks && somebody(p)) p->keys = 1, say(p, "press Enter, and talk with it");
#endif
    }
  } else if (!strcmp(kind, "slow")) {
    // More than the line takes: it dropped some, so what it reads now is told again, a second later.
    p->tokens = -MESSAGES_PER_SECOND;
    lock(p);
    for (i = 0; i < p->read_count; i++) p->reads[i].unsent = p->reads[i].known;
    unlock(p);
  } else if (!strcmp(kind, "err") || !strcmp(kind, "bye")) {
    static const struct { const char *why; int code; } byes[] = {{"replaced", REPLACED}, {"bad_key", BAD_KEY}, {"removed", REMOVED}, {"off", OFF}, {"bad_hello", BAD_HELLO}, {"claimed", CLAIMED}, {"released", RELEASED}};
    char *why = words_of(member(message, "why"), 60), *detail = words_of(member(message, "detail"), 300);
    if (*kind == 'b') {
      code = 1000;
      for (i = 0; i < (int)(sizeof byes / sizeof *byes); i++)
        if (!strcmp(why, byes[i].why)) code = byes[i].code;
    }
    if (code < 4000 && strcmp(why, "silent")) say(p, "the line says: %s%s%s", why, *detail ? ": " : "", detail);
    if (code == BAD_HELLO) p->line_ws.message.length = 0, put(&p->line_ws.message, detail);
    free(why);
    free(detail);
  }
  free(kind);
  return code;
}

// What waits, within what the line takes in a second: a sensor that changes all the time sends its newest value.
static int send_out(Chrysty *p) {
  uint64_t now = now_ms();
  int sent = 1;
  lock(p);
  if (p->photo.data) {
    text photo = p->photo;
    memset(&p->photo, 0, sizeof p->photo);
    unlock(p);
    sent = send_line(p, 2, photo.data, photo.length);
    if (!sent && !leaving(p)) say(p, "a photo of %u KB didn't leave in time: a smaller one leaves faster", (unsigned)(photo.length / 1024));
    free(photo.data);
    lock(p);
  }
  while (sent && p->outbox) {
    char *words = take(&p->outbox);
    unlock(p);
    sent = send_words(p, words);
    free(words);
    lock(p);
  }
  p->tokens += (double)(now - p->tokens_at) / 1000 * MESSAGES_PER_SECOND;
  if (p->tokens > MESSAGES_PER_SECOND) p->tokens = MESSAGES_PER_SECOND;
  p->tokens_at = now;
  while (sent && p->welcomed && p->tokens >= 1) {
    text words = NEW;
    int i, count = 0;
    for (i = 0; i < p->read_count && count < READS_PER_MESSAGE; i++) {
      struct read *read = &p->reads[i];
      if (!read->unsent) continue;
      read->unsent = 0;
      put(&words, count++ ? "," : "{\"t\":\"r\",\"r\":{");
      put_quoted(&words, read->name), put(&words, ":");
      if (read->kind == NUMBER) put_number(&words, read->value);
      else if (read->kind == TEXT) put_quoted(&words, read->text);
      else put(&words, read->kind == NOTHING ? "null" : read->value != 0 ? "true" : "false");
    }
    if (count) put(&words, "}}");
    else if (p->events) words.data = take(&p->events), p->event_count--;
    else break;
    unlock(p);
    p->tokens -= 1;
    sent = send_words(p, words.data);
    free(words.data);
    lock(p);
  }
  unlock(p);
  return sent;
}

// One open connection, until it ends. Returns the line's close code, or LOST.
static int talk(Chrysty *p) {
  uint64_t opened = now_ms(), news = opened, at_rest = opened, pinged = 0;
  int stopped = 0, said_moving = armed(p), code = LOST, sent;
  struct ws *ws = &p->line_ws;
  char *words = hello(p, said_moving);
  p->stop_by = (uint64_t)-1;
  lock(p);
  p->unclaimed = 0;
  unlock(p);
  sent = send_words(p, words);
  free(words);
  while (sent) {
    uint64_t now = now_ms(), since, quiet;
    int moving = armed(p), wait, got;
    if (leaving(p)) {
      send_out(p);
      send_line(p, 8, "\x03\xe8", 2);
      break;
    }
    if (!moving) at_rest = now;
    // Without news since... At rest the line's last word can be five seconds old, so what starts moving gets its two
    // seconds from there: never stopped at once on a line that is fine.
    since = moving && at_rest > news ? at_rest : news;
    quiet = now - since;
    p->stop_by = moving ? since + STOP_AFTER_MS - STOP_EARLY_MS : (uint64_t)-1;
    if (moving && quiet > STOP_AFTER_MS - STOP_EARLY_MS && !stopped) {
      stopped = 1;
      stop_now(p, "line_lost");
      moving = 0;
    } else if (quiet <= STOP_AFTER_MS - STOP_EARLY_MS) stopped = 0;
    // A line that went quiet is dropped, and opened again.
    if (quiet > (uint64_t)(moving || stopped ? STOP_AFTER_MS + 1000 : PING_IDLE_MS * 3 + 2000)) break;
    if (!chrysty_connected(p) && !p->unclaimed && now - opened > HELLO_MS) break;
    stop_what_takes_too_long(p);
#if !defined(ESP_PLATFORM)
    if (p->keys) look_at_keys(p);
#endif
    if (chrysty_connected(p) && moving != said_moving) {
      said_moving = moving;
      if (!(sent = send_words(p, moving ? "{\"t\":\"moving\",\"on\":true}" : "{\"t\":\"moving\",\"on\":false}"))) break;
      if (moving) pinged = 0;  // the fast beat starts now
    }
    if (now - pinged >= (uint64_t)(moving ? PING_MOVING_MS : PING_IDLE_MS)) {
      pinged = now;
      if (!(sent = send_words(p, "ping"))) break;
    }
    if (!(sent = send_out(p))) break;
    // While something runs, what it says goes at once.
    wait = moving || p->running ? 10 : 25;
    ready(ws->wire.at, 0, wait);
    while ((got = read_message(p, ws)) > 0) {
      news = now_ms();
      put_bytes(&ws->message, "", 0);
      if ((code = hear(p, ws->message.data)) != 0) break;
    }
    if (code == NEW_KEY) send_line(p, 8, "\x03\xe8", 2);
    if (code) break;
    if (got < 0) {
      code = got <= -4000 ? -got : LOST;
      break;
    }
  }
  return code;
}

static void live(Chrysty *p) {
  p->wait = 500;
  while (!leaving(p)) {
    int status, code = LOST, was, wait;
    if (!p->key) find_key(p);
    if (leaving(p)) break;
    if (p->key) {
      p->with_next = p->next != NULL;
      status = open_ws(p, &p->line_ws, p->key_line, "/v1/line", p->next ? p->next : p->key, "chrysty.v1");
      if (status == 101) {
        code = talk(p);
        wire_close(&p->line_ws.wire);
      } else if (status == 401) code = BAD_KEY;
      else if (!leaving(p)) not_there(p, p->key_line, status, p->line_ws.wire.why_not);
      lock(p);
      was = p->welcomed;
      p->welcomed = 0;
      while (p->outbox) free(take(&p->outbox));  // the line has forgotten what they answer
      free(p->photo.data);
      memset(&p->photo, 0, sizeof p->photo);
      unlock(p);
      if (leaving(p)) break;
      if (armed(p)) stop_now(p, "line_lost");  // nobody could stop it now
      if (code == BAD_KEY && p->with_next) {
        next_key(p, 0);  // the line gave another one since: the old one opens it
        continue;
      }
      if (code == NEW_KEY || code == CLAIMED || code == RELEASED) {
        // Somebody has it now, or nobody any more: it comes back at once, and hears which.
        if (code == RELEASED) say(p, "nobody has it any more: it waits for its next owner");
        rest(p, 50);
        continue;
      }
      if (code == BAD_KEY || code == REMOVED) {
        char *given = given_code(p);
        forget_key(p);
        if (code == REMOVED) fail(p, "this device was removed in the Studio: connect it again with a new code");
        else if (given) fail(p, "the line doesn't know this key: connect it again with a new code");
        else say(p, "this product is new here, connecting it again...");
        free(given);
      } else if (code == REPLACED) fail(p, "this product was started a second time: this copy stops");
      else if (code == BAD_HELLO) put_bytes(&p->line_ws.message, "", 0), fail(p, "the line can't read what this product can do: %s", p->line_ws.message.data);
      else if (was) say(p, "connection lost, connecting again...");
      if (code == OFF) {
        rest(p, 60000);
        continue;
      }
    }
    // Not all at the same moment, and longer each time. On this computer, a Studio that was closed is found again soon.
    {
      unsigned char luck;
      int near_by = !p->key || strstr(p->key_line, "//127.0.0.1") || strstr(p->key_line, "//localhost");
      randomly(&luck, 1);
      wait = p->wait * (80 + luck % 41) / 100;
      p->wait = p->wait * 2 > (near_by ? 5000 : 30000) ? (near_by ? 5000 : 30000) : p->wait * 2;
      rest(p, wait);
    }
  }
}

// --- Start, and the end ---

static int begin(Chrysty *p) {
  if (p->started) {
    say(p, "it is already started");
    return 0;
  }
  offer(p);
  if (p->mistake) {
    p->why = p->mistake;
    say(p, "%s", p->mistake);
    return 0;
  }
#if defined(_WIN32)
  { WSADATA what; WSAStartup(MAKEWORD(2, 2), &what); }
#endif
  p->why = "";
  p->started = 1;
  p->closing = p->over = 0;
  p->line_thread = p->work_thread = p->look_thread = p->draw_thread = 0;
  p->talk.its_thread = 0;
  p->talk.on = p->keys = 0;
  if (!start_thread(&p->work, work, p, 0) || !start_thread(&p->look, look, p, 0) || (p->talks && !start_thread(&p->talking, talking, p, 0)) || (p->draw && !start_thread(&p->drawing, drawing, p, EARS_STACK))) {
    fputs("chrysty: this computer gives no more threads\n", stderr);
    abort();
  }
  return 1;
}

static void run(Chrysty *p) {
  uint64_t from;
  int busy = 1, moving, told = 0;
  live(p);
  // Nothing is left moving behind a program that ends.
  moving = armed(p);
  lock(p);
  p->closing = 1;
  p->welcomed = 0;
  if (p->running) p->running->stopping = 1;
  wake(&p->wake);
  unlock(p);
  if (moving) stop_now(p, "stop");
  for (from = now_ms(); busy;) {
    char name[NAME + 1] = "";
    lock(p);
    if ((busy = p->running != NULL)) strcpy(name, p->running->can->name);
    unlock(p);
    if (busy && !told && now_ms() - from > 1000) say(p, "waiting for %s to end%s", name, p->interruptible ? " (Ctrl+C: right now)" : ""), told = 1;
    if (busy) pause_ms(10);
  }
  end_thread(p->work);
  end_thread(p->look);
  if (p->talks) end_thread(p->talking);
  if (p->draw) end_thread(p->drawing);
  while (p->queue || p->looks) {
    ChrystyCall **first = p->queue ? &p->queue : &p->looks, *call = *first;
    *first = call->next;
    forget_call(call);
  }
#if defined(_WIN32)
  WSACleanup();
#endif
  lock(p);
  p->started = 0;
  p->over = 1;
  unlock(p);
}

#if defined(ESP_PLATFORM)
int chrysty_start(Chrysty *p) {
  if (!begin(p)) return 1;
  p->line_thread = this_thread();
  run(p);
  return *p->why != 0;
}
#else
int chrysty_start(Chrysty *p) {
  void (*before)(int), (*before_end)(int);
  if (!begin(p)) return 1;
  interrupted = 0;
  p->interruptible = 1;
  // Ctrl+C (and what stops a service) closes it properly, unless your program has its own way.
  if ((before = signal(SIGINT, interrupt)) != SIG_DFL) signal(SIGINT, before);
  if ((before_end = signal(SIGTERM, interrupt)) != SIG_DFL) signal(SIGTERM, before_end);
  p->line_thread = this_thread();
  run(p);
  if (before == SIG_DFL) signal(SIGINT, SIG_DFL);
  if (before_end == SIG_DFL) signal(SIGTERM, SIG_DFL);
  p->interruptible = 0;
  return *p->why != 0;
}
#endif

THREAD(line) {
  Chrysty *p = (Chrysty *)given;
  lock(p);
  p->line_thread = this_thread();
  unlock(p);
  run(p);
  THREAD_END;
}
int chrysty_start_background(Chrysty *p) {
  if (!begin(p)) return 1;
  if (!start_thread(&p->line, line, p, 0)) {
    fputs("chrysty: this computer gives no more threads\n", stderr);
    abort();
  }
#if defined(_WIN32)
  CloseHandle(p->line);
#else
  pthread_detach(p->line);
#endif
  return 0;
}

// 1 when it is over. From one of your own functions it can't wait for itself: it closes once they have ended.
static int end(Chrysty *p) {
  uint64_t me = this_thread();
  int ours;
  lock(p);
  p->closing = 1;
  p->waiting++;
  wake(&p->wake);
  ours = !p->over && (me == p->line_thread || me == p->work_thread || me == p->look_thread || me == p->draw_thread || me == p->talk.ears_thread || me == p->talk.mouth_thread);
  while (!ours && !p->over) {
    unlock(p);
    pause_ms(5);
    lock(p);
  }
  p->waiting--;
  unlock(p);
  return !ours;
}
void chrysty_close(Chrysty *p) { end(p); }

void chrysty_free(Chrysty *p) {
  int i, others = 1;
  if (!p || !end(p)) return;
  // Another thread may have closed it, and still be looking for its end: it sees it first.
  while (others) {
    lock(p);
    others = p->waiting;
    unlock(p);
    if (others) pause_ms(1);
  }
  for (i = 0; i < p->can_count; i++) forget_can(&p->cans[i]);
  for (i = 0; i < p->read_count; i++) free(p->reads[i].about), free(p->reads[i].text);
  for (i = 0; i < p->tell_count; i++) free(p->tells[i].about);
  for (i = 0; i < p->rule_count; i++) forget_rule(&p->rules[i]);
  while (p->outbox) free(take(&p->outbox));
  while (p->events) free(take(&p->events));
  while (p->kept) free(take(&p->kept));
  free(p->about), free(p->program), free(p->code), free(p->line_given), free(p->mistake), free(p->stops), free(p->shows);
  free(p->talk.at), free(p->talk.why), free(p->microphone), free(p->speaker), free(p->camera);
  free(p->key), free(p->key_line), free(p->claim), free(p->next), free(p->trouble), free(p->typed), free(p->photo.data), free(p->look_is);
  close_ws(&p->line_ws);
  drop_locks(&p->lock, &p->wake);
  free(p);
}

