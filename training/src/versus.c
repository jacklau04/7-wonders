/* Which of two networks is stronger? Both play at the same tables, in the mix of games that the site's arena uses.
   ./versus FILE OTHER [games] [threads] */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include "search.h"

typedef struct { const Net *net; int from, to; long pairs; double ahead; } Share;

static void *play(void *arg) {
  Share *s = arg;
  for (int k = s->from; k < s->to; k++) {
    static __thread Game g;
    Setup setup;
    uint64_t rng = (uint64_t)k * 7919 + 11;
    const int n = 3 + k % 5, kind = k / 5 % 15; /* a fifth base games, a third with every expansion, the rest a random mix */
    const int modules = kind < 3 ? 0 : kind < 8 ? 127 : (int)(draw(&rng) & 127);
    const int mine = 1 + (int)(draw(&rng) % ((1u << n) - 2)); /* the seats of the first network, never none or all */
    shuffle_setup(&setup, n, modules, EXPERT | BONUS, draw(&rng)), start_game(&g, &setup);
    while (g.asked) {
      Move by[2][1][SEATS], move[SEATS] = {{0}};
      for (int w = 0; w < 2; w++) net_moves(&s->net[w], &g, 1, by[w], NULL);
      for (int i = 0; i < n; i++) if (g.asked >> i & 1) move[i] = by[!(mine >> i & 1)][0][i];
      take_turn(&g, move);
    }
    for (int i = 0; i < n; i++)
      for (int j = 0; j < n; j++) if (mine >> i & 1 && !(mine >> j & 1)) {
        const int a = final_place(&g, i), b = final_place(&g, j);
        s->pairs++, s->ahead += a < b ? 1 : a == b ? 0.5 : 0;
      }
  }
  return NULL;
}

int main(int argc, char **argv) {
  Net net[2];
  if (argc < 3) return fprintf(stderr, "usage: versus FILE OTHER [games] [threads]\n"), 1;
  for (int w = 0; w < 2; w++) if (!net_load(&net[w], argv[1 + w])) return fprintf(stderr, "%s is not a network this version can read\n", argv[1 + w]), 1;
  const int games = argc > 3 && atoi(argv[3]) > 0 ? atoi(argv[3]) : 2000;
  int threads = argc > 4 ? atoi(argv[4]) : 6;
  threads = threads < 1 ? 1 : threads > 32 ? 32 : threads;
  pthread_t thread[32];
  Share share[32], all = {0};
  for (int t = 0; t < threads; t++) {
    share[t] = (Share){.net = net, .from = (int)((long)games * t / threads), .to = (int)((long)games * (t + 1) / threads)};
    pthread_create(&thread[t], NULL, play, &share[t]);
  }
  for (int t = 0; t < threads; t++) pthread_join(thread[t], NULL), all.pairs += share[t].pairs, all.ahead += share[t].ahead;
  printf("%s finished ahead of %s %.0f%% of the time, in %d games. Equal networks get 50%%.\n", argv[1], argv[2], 100 * all.ahead / (double)all.pairs, games);
  return 0;
}
