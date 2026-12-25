/* How fast the rules are alone: random games on one core. usage: speed [seconds] [modules] [options] */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "rules.h"

int main(int argc, char **argv) {
  static Game g;
  static Move out[MOVES];
  static Price price[MOVES];
  const double seconds = argc > 1 ? atof(argv[1]) : 5;
  const int modules = argc > 2 ? atoi(argv[2]) : 127, options = argc > 3 ? atoi(argv[3]) : EXPERT | BONUS;
  uint64_t rng = 1, games = 0, decisions = 0, choices = 0;
  int most = 0;
  const clock_t start = clock();
  double used = 0;
  while (used < seconds) {
    for (int k = 0; k < 20; k++, games++) {
      Setup s;
      shuffle_setup(&s, 3 + (int)(games % 5), modules, options, draw(&rng));
      start_game(&g, &s);
      while (g.asked) {
        Move move[SEATS] = {{0, 0, 0, 0}};
        for (int i = 0; i < g.n; i++) {
          if (!(g.asked >> i & 1)) continue;
          const int n = moves(&g, i, out, price);
          if (n > most) most = n;
          move[i] = out[draw(&rng) % (unsigned)n];
          decisions++, choices += (unsigned)n;
        }
        take_turn(&g, move);
      }
      for (int i = 0; i < g.n; i++) { int points[COLUMNS]; score(&g, i, points); }
    }
    used = (double)(clock() - start) / CLOCKS_PER_SEC;
  }
  printf("%.0f games and %.0f decisions a second on one core; %.1f moves to choose from, at most %d; a game takes %zu bytes\n",
         (double)games / used, (double)decisions / used, (double)choices / (double)decisions, most, sizeof(Game));
  return 0;
}
