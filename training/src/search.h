/* Looks ahead with the network: imagines the hidden cards, tries the best moves and plays each game to the end. */
#ifndef SEARCH_H
#define SEARCH_H
#include "network.h"

enum { TRIES = 6 }; /* how many different moves one search compares */

/* The network's own move for every seat in g->asked. With rng it draws from its chances, without it takes the best. */
void net_moves(const Net *net, Game *g, int tables, Move (*move)[SEATS], uint64_t *rng);
/* The place in moves() of the best move for this seat, after playing `games` imagined games with each candidate. */
int search(const Net *net, const Game *g, int seat, int games, uint64_t *rng);
#endif
