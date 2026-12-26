/* A pretend sox, aplay and arecord: with it the tests open nobody's microphone and nobody's loudspeaker. Like the real
 * ones it plays whole blocks only: into the file that PRETEND_SOUND names. And it records somebody who hums. */
#if !defined(_WIN32)
#define _POSIX_C_SOURCE 199309L
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#include <windows.h>
static void rest(void) { Sleep(20); }
#else
#include <time.h>
static void rest(void) {
  struct timespec some = {0, 20 * 1000 * 1000};
  nanosleep(&some, NULL);
}
#endif

int main(int argc, char **argv) {
  static char block[4096];
  const int records = strstr(argv[0], "arecord") != NULL || !strcmp(argv[argc - 1], "-");
  const char *to = getenv("PRETEND_SOUND");
  FILE *file;
  if (!to) return 1;
#if defined(_WIN32)
  _setmode(_fileno(stdin), _O_BINARY);
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  if (records) {
    memset(block, 0x10, sizeof block);
    while (fwrite(block, 1, 640, stdout) == 640 && !fflush(stdout)) rest();
    return 0;
  }
  while (fread(block, 1, sizeof block, stdin) == sizeof block && (file = fopen(to, "ab")) != NULL) {
    fwrite(block, 1, sizeof block, file);
    fclose(file);
  }
  return 0;
}
