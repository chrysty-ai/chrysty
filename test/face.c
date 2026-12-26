/* Every feeling of a look, drawn by the kit's own code, with its eyes open and its mouth closed: ten pictures of 160 by 120
   dots, two bytes each, one after the other. face.test.ts compares them with what the other kits draw. */
#include "../src/chrysty.c"

int main(int argc, char **argv) {
  static uint16_t dots[160 * 120];
  static unsigned char row[161];
  static struct drawn d;
  float corners[CORNERS * 2], top, bottom;
  char *look = argc > 2 ? read_file(argv[1]) : NULL;
  FILE *out = argc > 2 ? fopen(argv[2], "wb") : NULL;
  int feels, i, y;
  if (!look || !out) return 1;
  d.scale = 120 / (float)BOARD_HIGH;
  for (feels = 0; feels < 10; feels++) {
    learn_face(&d, look, feels);
    for (i = 0; i < 160 * 120; i++) dots[i] = d.back;
    for (i = 0; i < d.count; i++) {
      const int count = put_corners(&d, &d.strokes[i], corners, &top, &bottom);
      for (y = 0; y < 120; y++)
        if (y + 1 > top && y < bottom) fill(dots + y * 160, row, 160, corners, count, y, d.strokes[i].ink);
    }
    fwrite(dots, sizeof dots, 1, out);
  }
  fclose(out), free(look);
  return 0;
}
