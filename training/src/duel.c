/* Does looking ahead help? One seat searches and the others play the same network without it.
   ./duel FILE [games] [imagined games for each move] [threads] [modules] */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include "search.h"

typedef struct { const Net *net; int from, to, imagined, modules, wins[2]; double fair, value[2]; long asked; } Share;

static void *play(void *arg) {
  Share *s = arg;
  for (int k = s->from; k < s->to; k++)
    for (int searching = 0; searching < 2; searching++) { /* the same deal with and without */
      static __thread Game g;
      Setup setup;
      Move move[1][SEATS], all[MOVES];
      Price price[MOVES];
      float out[SEATS];
      const int n = 3 + k % 5, seat = k / 5 % n;
      uint64_t rng = (uint64_t)k + 77;
      shuffle_setup(&setup, n, s->modules, EXPERT | BONUS, (uint64_t)k * 7919 + 5), start_game(&g, &setup);
      while (g.asked) {
        net_moves(s->net, &g, 1, move, NULL);
        if (searching && g.asked >> seat & 1 && moves(&g, seat, all, price) > 1) move[0][seat] = all[search(s->net, &g, seat, s->imagined, &rng)], s->asked++;
        take_turn(&g, move[0]);
      }
      results(&g, out);
      s->value[searching] += out[seat], s->wins[searching] += final_place(&g, seat) == 0, s->fair += 0.5 / n;
    }
  return NULL;
}

int main(int argc, char **argv) {
  Net net;
  if (argc < 2 || !net_load(&net, argv[1])) return fprintf(stderr, "usage: duel FILE [games] [imagined games] [threads] [modules]\n"), 1;
  const int games = argc > 2 ? atoi(argv[2]) : 400, imagined = argc > 3 ? atoi(argv[3]) : 32, modules = argc > 5 ? atoi(argv[5]) : 127;
  int threads = argc > 4 ? atoi(argv[4]) : 6;
  threads = threads < 1 ? 1 : threads > 32 ? 32 : threads;
  pthread_t thread[32];
  Share share[32] = {0}, all = {0};
  for (int t = 0; t < threads; t++) {
    share[t] = (Share){.net = &net, .from = games * t / threads, .to = games * (t + 1) / threads, .imagined = imagined, .modules = modules};
    pthread_create(&thread[t], NULL, play, &share[t]);
  }
  for (int t = 0; t < threads; t++) {
    pthread_join(thread[t], NULL);
    all.fair += share[t].fair, all.asked += share[t].asked;
    for (int k = 0; k < 2; k++) all.wins[k] += share[t].wins[k], all.value[k] += share[t].value[k];
  }
  printf("%d games, %d imagined for each move: won %.0f%% with the search and %.0f%% without it, an equal share is %.0f%%. Result %.2f against %.2f. %ld searches.\n",
         games, imagined, 100. * all.wins[1] / games, 100. * all.wins[0] / games, 100 * all.fair / games, all.value[1] / games, all.value[0] / games, all.asked);
  return 0;
}
