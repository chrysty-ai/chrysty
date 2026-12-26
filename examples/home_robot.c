#include <Chrysty.h>
#include <stdio.h>

static void drive(ChrystyCall *call, void *data) {
  (void)data;
  printf("Driving to the %s\n", chrysty_text(call, "room")); /* your own code here */
}

static double battery(void *data) {
  (void)data;
  return 82; /* your own code here */
}

int main(void) {
  Chrysty *robot = chrysty_product("A home robot with wheels");
  chrysty_hears(robot, NULL, NULL);  /* with its microphone */
  chrysty_speaks(robot, NULL, NULL); /* with its loudspeaker */
  chrysty_can(robot, "drive", "Drive to a room: kitchen, living room or bedroom", "room", drive, NULL);
  chrysty_reads(robot, "battery", "Battery left, in %", battery, NULL);
  chrysty_start(robot);
  return 0;
}
