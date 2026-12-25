/* Many games at once, for training from Python. envs.py calls these. */
#include <stdlib.h>
#include <string.h>
#include "search.h"

enum { OPTIONS = 128 }; /* no decision in training had more than 107 moves; later ones would be left out */

typedef struct {
  Game g;
  uint64_t rng;
  int modules, players;
  Move legal[SEATS][OPTIONS];
  int count[SEATS];
} Table;

static void deal(Table *t) {
  Setup s;
  int n = t->players ? t->players : 3 + (int)(draw(&t->rng) % 5), modules = t->modules < 0 ? mix_modules(&t->rng) : t->modules;
  shuffle_setup(&s, n, modules, EXPERT | BONUS, draw(&t->rng)), start_game(&t->g, &s);
}

void batch_sizes(int *out) { out[0] = INPUTS, out[1] = PARTS, out[2] = PIECES, out[3] = OPTIONS, out[4] = SEATS, out[5] = NO_PART; }
/* players 0: 3 to 7 at random. modules -1: another mix for each game, see mix_modules. */
Table *batch_new(int tables, int players, int modules, uint64_t seed) {
  Table *t = calloc((size_t)tables, sizeof *t);
  for (int k = 0; t && k < tables; k++) t[k].rng = seed + (uint64_t)k * 1000003, t[k].players = players, t[k].modules = modules, deal(&t[k]);
  return t;
}
void batch_free(Table *t) { free(t); }

/* For each seat of each table: what it sees, the parts of its legal moves and how many it has. 0 moves: not its turn. */
void batch_look(Table *t, int tables, float *x, uint16_t *parts, int32_t *count) {
  static __thread Move all[MOVES];
  static __thread Price price[MOVES];
  for (int k = 0; k < tables; k++) {
    Game *g = &t[k].g;
    int total[SEATS], column[COLUMNS];
    for (int i = 0; i < g->n; i++) score(g, i, column), total[i] = column[COLUMNS - 1];
    for (int i = 0; i < SEATS; i++) {
      const int at = k * SEATS + i;
      count[at] = t[k].count[i] = 0;
      if (!(g->asked >> i & 1)) continue;
      const int found = moves(g, i, all, price), n = found < OPTIONS ? found : OPTIONS;
      count[at] = t[k].count[i] = n, memcpy(t[k].legal[i], all, (size_t)n * sizeof *all);
      look(g, i, total, all, price, n, x + (size_t)at * INPUTS), parts_of(g, i, all, price, n, (Parts *)(parts + (size_t)at * OPTIONS * PIECES));
    }
  }
}

/* choice: the place of each seat's move in the list from batch_look. A finished game pays its rewards and a new one starts.
   Returns -1, or the first table with a choice that is not legal; then nothing has moved. */
int batch_step(Table *t, int tables, const int32_t *choice, float *reward, uint8_t *done, int32_t *place) {
  for (int k = 0; k < tables; k++)
    for (int i = 0; i < SEATS; i++) if (t[k].g.asked >> i & 1 && (choice[k * SEATS + i] < 0 || choice[k * SEATS + i] >= t[k].count[i])) return k;
  memset(reward, 0, (size_t)(tables * SEATS) * sizeof *reward);
  for (int k = 0; k < tables; k++) {
    Move move[SEATS] = {{0}};
    for (int i = 0; i < SEATS; i++) if (t[k].g.asked >> i & 1) move[i] = t[k].legal[i][choice[k * SEATS + i]];
    take_turn(&t[k].g, move);
    if ((done[k] = !t[k].g.asked)) {
      results(&t[k].g, reward + k * SEATS);
      for (int i = 0; i < SEATS; i++) place[k * SEATS + i] = i < t[k].g.n ? final_place(&t[k].g, i) : -1;
      deal(&t[k]);
    }
  }
  return -1;
}

void batch_players(const Table *t, int tables, int32_t *out) { for (int k = 0; k < tables; k++) out[k] = t[k].g.n; }
Net *batch_net(const char *path) {
  Net *net = malloc(sizeof *net);
  return net_load(net, path) ? net : (free(net), NULL);
}
void batch_net_free(Net *net) { net_free(net), free(net); }

/* What a trained network would choose for every seat, after batch_look. best: 0 draws from its chances. */
void batch_think(Table *t, int tables, const Net *net, int best, uint64_t seed, int32_t *choice) {
  for (int k = 0; k < tables; k++) {
    Move move[1][SEATS];
    seed += 0x9e3779b97f4a7c15u;
    uint64_t rng = seed;
    net_moves(net, &t[k].g, 1, move, best ? NULL : &rng);
    for (int i = 0; i < SEATS; i++) {
      choice[k * SEATS + i] = 0;
      for (int j = 0; t[k].g.asked >> i & 1 && j < t[k].count[i]; j++) if (!memcmp(&t[k].legal[i][j], &move[0][i], sizeof(Move))) choice[k * SEATS + i] = j;
    }
  }
}
/* The same for one seat, with the search. */
int batch_search(const Table *t, int table, const Net *net, int seat, int games, uint64_t seed) { return search(net, &t[table].g, seat, games, &seed); }
