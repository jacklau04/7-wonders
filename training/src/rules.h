/* The rules of the base game and every expansion in C, for training.
   tests/test_native.py checks each decision against the game that runs online. */
#ifndef RULES_H
#define RULES_H
#include <stdint.h>

enum { WOOD, STONE, CLAY, ORE, GLASS, LOOM, PAPYRUS };
enum { BROWN, GREY, BLUE, YELLOW, RED, GREEN, PURPLE, BLACK, WHITE, COLORS };
enum { LEADERS = 1, CITIES = 2, WONDERPACK = 4, EDIFICE = 8, PROMOS = 16, BABEL = 32, ARMADA = 64 };
enum { TEAMS = 1, EXPERT = 2, BONUS = 4 }; /* options: pairs of partners, the 15 expert Leaders, the 6 Leaders for Cities */
enum { CARDS = 213, BOARDS = 18, SEATS = 7, HAND = 9, LEADER_HAND = 24, CITY = 48, SLOTS = 48, PICKS = 48, MOVES = 1024,
       PROJECT_CARDS = 15, ISLAND_CARDS = 27 };

/* What the acting seats decide. */
enum { DRAFT, TILE, RECRUIT, PLAY, LAST_CARD, FROM_DISCARDS, EXTRA_LEADER, COPY_LEADER, BURY_LEADER, LOSS, RETURN_TOKEN, PENALTY,
       PICK_FLEET, PICK_ISLAND, PICK_WAR, PICK_NAVAL, GIVE_LEADER, TAKE_LEADER, PICK_STAGE, OVER };
enum { BUILD, FREE, STAGE, SELL, LAY, SKIP, PICK };
enum { JOIN = 1, SAIL = 2, FREEZE = 4 };

/* card: the card played, or what is picked: a card, tile, island, track (0-3), number of coins, token (13 is 1 and 3)
   or 0 / 1 for no / yes. option: which Wonder stage, or the tile to lay. */
typedef struct { uint8_t kind, card, option, flags; } Move;
/* cost: all coins paid, without a project. cost < 0: not possible. The rest is who gets how much of it. */
typedef struct { int16_t cost; int8_t left, right, far[2], free; } Price;

typedef struct { uint8_t what, scope; uint16_t colors; int8_t coins, points, limit, value; uint8_t good; } Tally;
typedef struct {
  uint8_t slots, makes[2], science, special, tallies;
  int8_t shields, points, coins;
  Tally tally[2];
  uint8_t wild, last, naval, olympia, finish, trade_side, trade_goods, discard, discard_order, free_builds, copy_guild;
  uint8_t debt, debt_scope, plunder, plunder_scope, grant, grant_scope, per, per_what, per_scope, diplomacy, token, cash_defeats;
  uint16_t set_colors, free_colors;
  uint8_t set_points, set_bonus, copy_science, income, income_color, income_chain, income_trade, nero, redirect, cheap, cheap_units;
  uint8_t bank, private_slot, leader_off, leader_off_near, draw_leaders, recruit, copy_leader, bury, under, pawn, repeat_guild, variety;
  uint8_t pawn_set, fewer, harbor, war_choice, swap, stevie, freeze, tile_coins, tile_points;
  uint8_t fleet, moves, pirates, island, far_side, far_count, fleet_power, majority, level_points, island_points, best_color;
  int8_t board;
} Fx;
typedef struct { uint8_t color, age, need, guild, expert, bonus, silent, coins, units, needs[8]; uint64_t opens[4]; Fx fx; } Card;
typedef struct { uint8_t coins, units, needs[8]; Fx fx; } Stage;
typedef struct { uint8_t need, start, slots, any_order, extra; Fx fx; uint8_t forms[4], copy[4][2]; Stage stage[4][3]; } Board;
typedef struct { uint8_t age, cost, color, coins, tokens; Fx fx; } Project;
typedef struct { uint8_t linked, step[4][6][3]; } Yard;

typedef struct {
  /* what the player has */
  const Board *board;
  const Stage *form[4][4];
  uint8_t wonder, night, forms[4], built, stages, stage_slot[4], stage_form[4], under[4];
  uint8_t cards, card[CITY], copies, copied[4], buried, buried_card[4], isles, isle[12], rewards, reward[12];
  uint64_t has[4];
  int16_t coins, debt, naval_points, edifice_debt;
  uint8_t token[4]; /* defeats, then victories worth 1, 3 and 5 */
  uint8_t diplomacy, free_used, froze, tiles, tile[3], laid, pawns[3], joined, fleet[4], boarded, war_choice;
  uint8_t leaders, leader[LEADER_HAND], held, hand[HAND];
  /* what is still owed at the end of a turn */
  uint8_t discard[7], bury, recruit, copy_leader, swap, waves, wave[8];
  int16_t loss;
  int bonus_stamp;
  /* what all of that adds up to, see refresh() */
  uint8_t stale;
  uint8_t own, own_slot[SLOTS], own_many[SLOTS], sells, sell_slot[SLOTS], sell_many[SLOTS]; /* many: equal ones in a row */
  uint8_t shields, science[3], wild, last, olympia, naval, nero, redirect, bank, set_bonus, copy_science, majority, copy_guild, repeat_guild;
  uint8_t cheap[10], leader_off, leader_off_near, far[2], far_first, fleet_income, fleet_discount, fleet_power, free_builds, harbor, freeze, tile_coins;
  uint8_t income_color[COLORS], income_chain, income_trade, color[COLORS], price[2][7], chooses_war;
  uint16_t free_colors;
  uint64_t chains[4];
} Seat;

typedef struct { uint8_t routine, a, b, c; uint16_t at; } Frame;
typedef struct { const Fx *fx; uint8_t seat, plunder; } Pending; /* without fx: everyone else loses plunder coins */

typedef struct {
  uint8_t n, modules, options, age, turn, last_turn, ask, asked; /* asked: seats that must move, one bit each */
  uint8_t mode; /* like ask, for the engine itself: picks count as PLAY once they are answered */
  uint8_t depth, frozen_hands, final;
  Frame frame[8];
  Move answer[SEATS];
  uint8_t picks[SEATS], pick[SEATS][PICKS];
  Seat seat[SEATS];
  uint8_t discards[CARDS];
  uint8_t box, leader_box[80];
  uint8_t project[3], pawns[3], state[3]; /* state: 0 open, 1 built, 2 failed */
  uint8_t placed, tower[24], laid[2 * SEATS], tiles_down; /* a seat can lay a second tile with its last card */
  uint32_t tiles; /* the visible ones, one bit each */
  uint8_t yard[SEATS], isles[3], isle[3][9], explorers, explorer[2 * SEATS][2], sents, sent[2 * SEATS][2], tax[SEATS], pirates[SEATS];
  uint8_t offers[SEATS], offer[SEATS][9], moved[SEATS], wave[SEATS];
  uint8_t penalty_cards; /* whether the failed project takes a card */
  uint8_t swapper, givers, given, gift[SEATS];
  uint8_t token_choice[SEATS]; /* bits 1 to 3 */
  int telesilla;
  uint8_t pending; Pending pend[96];
  uint8_t collecting, payouts; struct { const Fx *fx; uint8_t seat; } payout[96];
  uint8_t hands, deck[3][SEATS * HAND], start_tile[SEATS][3];
  uint64_t rng;
} Game;

/* Everything that chance decides before the first move. */
typedef struct {
  uint8_t n, modules, options, wonder[SEATS], night[SEATS], leader[SEATS][4], box, leader_box[80], project[3], yard[SEATS];
  uint8_t isles[3], isle[3][9], tile[SEATS][3], hands, deck[3][SEATS * HAND];
  uint64_t rng;
} Setup;

enum { COLUMNS = 15 }; /* military, treasury, wonders, civilian, commercial, guilds, science, leaders, cities, fleet, naval, islands, babel, edifices, total */

uint64_t draw(uint64_t *rng);
int mix_modules(uint64_t *rng);
void shuffle_setup(Setup *s, int n, int modules, int options, uint64_t seed);
void start_game(Game *g, const Setup *s);
int moves(Game *g, int seat, Move *out, Price *price);
void take_turn(Game *g, const Move *move); /* one move for each seat, read for the seats in asked */
void score(Game *g, int seat, int out[COLUMNS]);
const Seat *seat_at(Game *g, int seat); /* with everything it adds up to */
int naval_strength(Game *g, int seat);
int sailing(const Game *g, int seat, Move move); /* the fleet that a move with SAIL sends out */
void results(Game *g, float *out); /* what the network learns to win: about -1 to 1 for each seat */
void imagine(Game *g, int seat, uint64_t seed); /* deals everything this seat cannot see again */
int final_place(Game *g, int seat); /* 0 for the winner; partners share a place */
#endif
