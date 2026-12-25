/* What the test and other languages may call. */
#include <stdlib.h>
#include <string.h>
#include "network.h"

int rules_size(void) { return (int)sizeof(Game); }
int rules_setup_size(void) { return (int)sizeof(Setup); }
void rules_shuffle(Setup *s, int n, int modules, int options, uint64_t seed) { shuffle_setup(s, n, modules, options, seed); }
void rules_start(Game *g, const Setup *s) { start_game(g, s); }
int rules_ask(const Game *g) { return g->ask; }
int rules_asked(const Game *g) { return g->asked; }
int rules_moves(Game *g, int seat, Move *out, Price *price) { return moves(g, seat, out, price); }
void rules_step(Game *g, const Move *move) { take_turn(g, move); }
void rules_score(Game *g, int seat, int *out) { score(g, seat, out); }
int rules_place(Game *g, int seat) { return final_place(g, seat); }
/* coins, debt, defeats, victories worth 1, 3 and 5, diplomacy, cards, stages, tiles laid, the four fleets, islands, Leaders in hand */
void rules_state(const Game *g, int seat, int *out) {
  const Seat *p = &g->seat[seat];
  const int all[] = {p->coins, p->debt, p->token[0], p->token[1], p->token[2], p->token[3], p->diplomacy, p->cards, p->stages, p->laid,
                     p->fleet[0], p->fleet[1], p->fleet[2], p->fleet[3], p->isles, p->leaders};
  for (int k = 0; k < 16; k++) out[k] = all[k];
}
/* What the seat sees, the parts of its moves, and the network's score for each move. */
int rules_think(Game *g, int seat, const char *path, float *x, uint16_t *parts, float *scores) {
  static Move option[MOVES];
  static Price price[MOVES];
  Parts of[MOVES];
  float all[PARTS], value;
  int total[SEATS];
  Net net;
  for (int i = 0; i < g->n; i++) {
    int out[COLUMNS];
    score(g, i, out), total[i] = out[COLUMNS - 1];
  }
  const int count = moves(g, seat, option, price);
  look(g, seat, total, option, price, count, x), parts_of(g, seat, option, price, count, of);
  memcpy(parts, of, (size_t)count * sizeof *of);
  if (!net_load(&net, path)) return 0;
  float *h = malloc(sizeof(float) * (size_t)(2 * net.hidden));
  static float is[INPUTS];
  static uint16_t at[INPUTS], part[PARTS];
  Row row = {is, at, part, 0, distinct_parts(of, count, part)};
  for (int k = 0; k < INPUTS; k++) if (x[k] != 0) at[row.inputs] = (uint16_t)k, is[row.inputs++] = x[k];
  net_run(&net, &row, 1, h, all, &value);
  for (int k = 0; k < count; k++) scores[k] = move_score(all, of[k]);
  free(h), net_free(&net);
  return count;
}
int rules_random_net(const char *path, int hidden, uint64_t seed) {
  Net net = net_new(hidden, seed);
  const int ok = net_save(&net, path);
  net_free(&net);
  return ok;
}
