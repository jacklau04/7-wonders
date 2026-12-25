/* The network: two hidden layers, a value for the seat, and a number for every part a move can be made of. */
#ifndef NETWORK_H
#define NETWORK_H
#include "rules.h"

/* What the network sees. neural.py lists the online game in exactly this order. */
enum {
  NEAR = 90, FAR = 9, STAGES_SEEN = 8,
  INPUTS = 3 * NEAR + 4 * FAR + 4 * CARDS + 2 * STAGES_SEEN + 19 + 3 + 8 + 5 + 7 + 3 + 25 + 25 + ISLAND_CARDS + PROJECT_CARDS + 12 + 7 + 1
};
/* The parts of a move. The score of a move is the sum of its parts, so what is learned about burying a card
   holds for every stage, and what is learned about a stage holds for every card. */
enum {
  TAKE = 0, GIVE = TAKE + CARDS, ACTION = GIVE + CARDS, CHOICE = ACTION + 7 * 8, TILE_LAID = CHOICE + 16, TILE_KEPT = TILE_LAID + 25,
  SAILS = TILE_KEPT + 25, FREE_FLEET = SAILS + 4, ISLAND = FREE_FLEET + 4, COST = ISLAND + ISLAND_CARDS, PAYS = COST + 16,
  LOSES = PAYS + 4, TOKENS = LOSES + 16, WAR = TOKENS + 16, NAVAL_WAR = WAR + 2, NO_PART = NAVAL_WAR + 2, PARTS, PIECES = 6
};
typedef uint16_t Parts[PIECES]; /* unused places hold NO_PART, which always counts 0 */

typedef struct {
  int hidden, size;
  float *all;                                   /* every weight in one block, in this order: */
  float *w1, *b1, *w2, *b2, *wp, *bp, *wv, *bv;
} Net;

Net net_new(int hidden, uint64_t seed);
void net_copy(Net *to, const Net *from);
void net_free(Net *net);
int net_save(const Net *net, const char *path);
int net_load(Net *net, const char *path);
/* One decision: the inputs that are not 0, and the parts that its legal moves are made of. */
typedef struct { const float *is; const uint16_t *at, *part; int inputs, parts; } Row;
int distinct_parts(const Parts *option, int count, uint16_t *part);
/* h: rows * hidden * 2 of working space. out: rows * PARTS, of which only each row's own parts are written. */
void net_run(const Net *net, const Row *row, int rows, float *h, float *out, float *value);
/* Adds to grad the slope of a loss whose slopes at the outputs are dp and dv, after net_run on the same rows. */
void net_learn(const Net *net, const Row *row, int rows, const float *h, const float *dp, const float *dv, float *work, Net *grad);

/* total: every seat's score now, which all the seats of a table share. */
void look(Game *g, int seat, const int *total, const Move *move, const Price *price, int count, float *x);
void parts_of(const Game *g, int seat, const Move *move, const Price *price, int count, Parts *out);
static inline float move_score(const float *parts, const uint16_t *of) {
  return parts[of[0]] + parts[of[1]] + parts[of[2]] + parts[of[3]] + parts[of[4]] + parts[of[5]];
}
#endif
