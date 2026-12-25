#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "search.h"

enum { ROWS = 64, OPTIONS = 256 };

typedef struct {
  float x[INPUTS], is[ROWS][INPUTS], out[ROWS * PARTS], value[ROWS], *h;
  uint16_t at[ROWS][INPUTS], part[ROWS][PARTS];
  Parts option[ROWS][OPTIONS];
  Move legal[ROWS][OPTIONS], *to[ROWS];
  int count[ROWS], rows;
  Row row[ROWS];
} Desk;

static Desk *desk_of(const Net *net) {
  static __thread Desk *desk;
  static __thread int hidden;
  if (!desk) desk = calloc(1, sizeof *desk);
  if (hidden != net->hidden) desk->h = realloc(desk->h, sizeof(float) * (size_t)(2 * ROWS * net->hidden)), hidden = net->hidden;
  return desk;
}

static void answer(const Net *net, Desk *d, uint64_t *rng) {
  if (!d->rows) return;
  net_run(net, d->row, d->rows, d->h, d->out, d->value);
  for (int r = 0; r < d->rows; r++) {
    float score[OPTIONS], sum = 0;
    int best = 0;
    for (int k = 0; k < d->count[r]; k++) score[k] = move_score(d->out + r * PARTS, d->option[r][k]), best = score[k] > score[best] ? k : best;
    if (rng) {
      const float top = score[best];
      for (int k = 0; k < d->count[r]; k++) sum += score[k] = expf(score[k] - top);
      float u = sum * (float)(draw(rng) >> 40) / 16777216.f;
      for (best = 0; best < d->count[r] - 1 && (u -= score[best]) >= 0;) best++;
    }
    *d->to[r] = d->legal[r][best];
  }
  d->rows = 0;
}

/* Puts one seat's decision on the desk. Returns how many moves it has. */
static int ask_net(const Net *net, Desk *d, Game *g, int seat, const int *total, Move *to, uint64_t *rng) {
  static __thread Move all[MOVES];
  static __thread Price price[MOVES];
  const int found = moves(g, seat, all, price), count = found < OPTIONS ? found : OPTIONS;
  if (count == 1) return *to = all[0], 1;
  if (d->rows == ROWS) answer(net, d, rng);
  const int r = d->rows++;
  look(g, seat, total, all, price, count, d->x), parts_of(g, seat, all, price, count, d->option[r]);
  memcpy(d->legal[r], all, (size_t)count * sizeof *all);
  Row row = {d->is[r], d->at[r], d->part[r], 0, distinct_parts(d->option[r], count, d->part[r])};
  for (int k = 0; k < INPUTS; k++) if (d->x[k] != 0) d->at[r][row.inputs] = (uint16_t)k, d->is[r][row.inputs++] = d->x[k];
  d->row[r] = row, d->count[r] = count, d->to[r] = to;
  return count;
}

static void totals(Game *g, int *total) {
  int column[COLUMNS];
  for (int i = 0; i < g->n; i++) score(g, i, column), total[i] = column[COLUMNS - 1];
}

void net_moves(const Net *net, Game *g, int tables, Move (*move)[SEATS], uint64_t *rng) {
  Desk *d = desk_of(net);
  for (int t = 0; t < tables; t++) {
    int total[SEATS];
    if (g[t].asked) totals(&g[t], total);
    for (int m = g[t].asked; m; m &= m - 1) {
      const int i = __builtin_ctz(m);
      ask_net(net, d, &g[t], i, total, &move[t][i], rng);
    }
  }
  answer(net, d, rng);
}

int search(const Net *net, const Game *now, int seat, int games, uint64_t *rng) {
  Desk *d = desk_of(net);
  Game g = *now;
  Move first, pick[TRIES];
  int total[SEATS], place[TRIES], tries = 0;
  float score[OPTIONS], top = -1e30f;
  totals(&g, total);
  const int count = ask_net(net, d, &g, seat, total, &first, NULL);
  if (count == 1) return 0;
  net_run(net, d->row, 1, d->h, d->out, d->value), d->rows = 0;
  for (int k = 0; k < count; k++) score[k] = move_score(d->out, d->option[0][k]), top = score[k] > top ? score[k] : top;
  while (tries < TRIES && tries < count) { /* the moves that the network plays at least once in 50 times as often as its best */
    int best = 0;
    for (int k = 1; k < count; k++) if (score[k] > score[best]) best = k;
    if (score[best] < top - 3.9f) break;
    pick[tries] = d->legal[0][best], place[tries++] = best, score[best] = -1e30f;
  }
  if (tries < 2) return place[0];
  Game *table = malloc(sizeof(Game) * (size_t)(tries * games));
  Move(*move)[SEATS] = malloc(sizeof *move * (size_t)(tries * games));
  for (int s = 0; s < games; s++) {
    g = *now, imagine(&g, seat, draw(rng));
    net_moves(net, &g, 1, move, NULL); /* what the others do does not depend on this move */
    for (int k = 0; k < tries; k++) {
      Move mine[SEATS];
      memcpy(mine, move[0], sizeof mine), mine[seat] = pick[k];
      table[s * tries + k] = g, take_turn(&table[s * tries + k], mine);
    }
  }
  for (int live = 1; live;) {
    live = 0;
    net_moves(net, table, tries * games, move, NULL);
    for (int t = 0; t < tries * games; t++) if (table[t].asked) take_turn(&table[t], move[t]), live = 1;
  }
  /* The same imagined cards for every move, so only the differences count. Leave the network's move only for a clear gain. */
  int best = 0;
  double gain = 0;
  for (int k = 1; k < tries; k++) {
    double sum = 0, squares = 0;
    for (int s = 0; s < games; s++) {
      float base[SEATS], other[SEATS];
      results(&table[s * tries], base), results(&table[s * tries + k], other);
      const double more = other[seat] - base[seat];
      sum += more, squares += more * more;
    }
    const double mean = sum / games, error = sqrt((squares / games - mean * mean) / games);
    if (mean - error > gain) best = k, gain = mean - error;
  }
  free(table), free(move);
  return place[best];
}
