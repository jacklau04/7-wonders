#include "rules.h"
#include <stddef.h>
#include <string.h>
#include "cards.h"

/* The Python engine in seven_wonders/engine is the reference. Where two payments cost the same, this one picks
   the payment that engine finds first, so the search order below matters. */

enum { NAVAL_END = 6 };
static const uint8_t NAVAL[7] = {0, 1, 2, 3, 4, 5, 8}, LEVEL[7] = {0, 1, 1, 2, 2, 3, 4}; /* red fleet; commercial level */
static const uint8_t FLEET_COINS[7] = {0, 0, 2, 3, 4, 5, 0}, TAX[7] = {0, 0, 1, 0, 2, 0, 4};
static const uint8_t FLEET_POINTS[7] = {0, 1, 2, 4, 6, 8, 10}, EXPLORE[7] = {0, 0, 1, 0, 2, 0, 3};
static const uint8_t PAWNS[8] = {0, 0, 2, 2, 3, 3, 4, 5}, FAILED[3] = {2, 3, 5}, TOWER_POINTS[4] = {0, 2, 5, 10};
static const uint8_t TRACK[COLORS] = {9, 9, 2, 1, 0, 3, 9, 9, 9}; /* the fleet of a color */
static const uint8_t RANK[7] = {6, 5, 0, 3, 1, 2, 4};             /* resources by their English name */

#define L(i) ((i) + 1 == g->n ? 0 : (i) + 1)
#define R(i) ((i) == 0 ? g->n - 1 : (i) - 1)
#define EACH(i, mask) for (int m_##i = (mask), i; m_##i && (i = __builtin_ctz(m_##i), 1); m_##i &= m_##i - 1)
#define TILE_ON(t) (g->tiles >> (t) & 1)
#define EVERYONE ((uint8_t)((1 << g->n) - 1))

static int in(const uint64_t *set, int k) { return set[k >> 6] >> (k & 63) & 1; }
static void put(uint64_t *set, int k) { set[k >> 6] |= 1ull << (k & 63); }

uint64_t draw(uint64_t *s) { /* splitmix64 */
  uint64_t z = (*s += 0x9e3779b97f4a7c15ull);
  z = (z ^ z >> 30) * 0xbf58476d1ce4e5b9ull;
  z = (z ^ z >> 27) * 0x94d049bb133111ebull;
  return z ^ z >> 31;
}
static int below(uint64_t *s, int n) { return (int)((unsigned __int128)draw(s) * (unsigned)n >> 64); }
static void shuffle(uint64_t *s, uint8_t *a, int n) {
  for (int i = n - 1; i > 0; i--) {
    int j = below(s, i + 1);
    uint8_t t = a[i];
    a[i] = a[j], a[j] = t;
  }
}
static void drop(uint8_t *list, uint8_t *count, int value) { /* the first one, keeping the order */
  int k = 0;
  while (list[k] != value) k++;
  for (--*count; k < *count; k++) list[k] = list[k + 1];
}

/* ---- what a city adds up to ---- */
static void slot(uint8_t *list, uint8_t *many, uint8_t *count, int from, int makes, int times) {
  if (*count > from && list[*count - 1] == makes) many[*count - 1] = (uint8_t)(many[*count - 1] + times);
  else list[*count] = (uint8_t)makes, many[(*count)++] = (uint8_t)times;
}

static void add_fx(Seat *p, const Fx *f, int silent) {
  p->shields = (uint8_t)(p->shields + f->shields);
  if (f->science) p->science[f->science - 1]++;
  if (!f->special) return;
  p->wild += f->wild, p->last |= f->last, p->olympia |= f->olympia, p->naval += f->naval;
  p->nero += f->nero, p->redirect |= f->redirect, p->bank += f->bank, p->set_bonus += f->set_bonus;
  p->copy_science += f->copy_science, p->majority += f->majority, p->copy_guild += f->copy_guild, p->repeat_guild += f->repeat_guild;
  if (f->cheap) p->cheap[f->cheap - 1] += f->cheap_units;
  p->leader_off += f->leader_off, p->leader_off_near += f->leader_off_near;
  if (f->far_side) {
    if (!p->far[0] && !p->far[1]) p->far_first = f->far_side - 1;
    p->far[f->far_side - 1] += f->far_count;
  }
  p->fleet_power |= f->fleet_power, p->fleet_income += f->fleet_power == 8, p->fleet_discount += f->fleet_power == 4;
  p->free_builds += f->free_builds, p->harbor |= f->harbor, p->freeze |= f->freeze, p->tile_coins += f->tile_coins;
  p->chooses_war |= f->war_choice, p->free_colors |= f->free_colors;
  if (f->income_color) p->income_color[f->income_color - 1] += f->income;
  else if (f->income_chain) p->income_chain += f->income;
  else p->income_trade += f->income;
  if (!silent)
    for (int side = 0; side < 2; side++)
      if (f->trade_side >> side & 1)
        for (int m = f->trade_goods; m; m &= m - 1) p->price[side][__builtin_ctz(m)] = 1;
}

static void refresh(const Game *g, Seat *p) {
  memset(&p->own, 0, sizeof *p - offsetof(Seat, own));
  memset(p->price, 2, sizeof p->price);
  const Fx *extra[24];
  int extras = 0, made = p->board->start, start = p->board->start != 0, private_slots = p->board->fx.private_slot;
  for (int k = 0; k < p->stages; k++) extra[extras++] = &p->form[p->stage_slot[k]][p->stage_form[k]]->fx;
  for (int k = 0; k < p->copies; k++) extra[extras++] = &CARD[p->copied[k]].fx;
  for (int k = 0; k < p->rewards; k++) extra[extras++] = &PROJECT[p->reward[k]].fx;
  for (int k = 0; k < p->isles; k++) extra[extras++] = &ISLE[p->isle[k]].fx;
  if (start) slot(p->own_slot, p->own_many, &p->own, 0, made, 1), slot(p->sell_slot, p->sell_many, &p->sells, 0, made, 1);
  for (int k = 0; k < p->board->fx.slots; k++) slot(p->own_slot, p->own_many, &p->own, 0, p->board->fx.makes[k], 1);
  add_fx(p, &p->board->fx, 0);
  for (int k = 0; k < p->cards; k++) {
    const Card *c = &CARD[p->card[k]];
    const Fx *f = &c->fx;
    const int silent = c->silent && TILE_ON(4);
    p->color[c->color]++;
    for (int w = 0; w < 4; w++) p->chains[w] |= c->opens[w];
    if (f->slots) {
      const int sells = c->color <= GREY, single = f->slots == 1 && !(f->makes[0] & (f->makes[0] - 1));
      const int off = c->color == BROWN ? TILE_ON(3) && !single : silent, times = c->color == BROWN && single && TILE_ON(20) ? 12 : 1;
      for (int s = 0; s < f->slots; s++) {
        if (sells) made |= f->makes[s];
        if (off) continue;
        slot(p->own_slot, p->own_many, &p->own, 0, f->makes[s], times);
        if (sells) slot(p->sell_slot, p->sell_many, &p->sells, start, f->makes[s], times);
      }
    }
    private_slots |= f->private_slot;
    add_fx(p, f, silent);
  }
  for (int k = 0; k < extras; k++) {
    for (int s = 0; s < extra[k]->slots; s++) slot(p->own_slot, p->own_many, &p->own, 0, extra[k]->makes[s], 1);
    private_slots |= extra[k]->private_slot;
    add_fx(p, extra[k], 0);
  }
  if (private_slots) /* Black Market, Secret Warehouse and the like: the resources this city makes, or those it does not */
    for (int k = 0; k < p->cards + extras; k++) {
      const int kind = k < p->cards ? CARD[p->card[k]].fx.private_slot : extra[k - p->cards]->private_slot, makes = kind == 1 ? 127 & ~made : kind == 2 ? made : 0;
      if (makes) slot(p->own_slot, p->own_many, &p->own, 0, makes, 1);
    }
  if (g->tiles) {
    if (TILE_ON(17)) slot(p->own_slot, p->own_many, &p->own, 0, 1 << WOOD | 1 << STONE, 1);
    if (TILE_ON(18)) slot(p->own_slot, p->own_many, &p->own, 0, 1 << CLAY | 1 << ORE, 1);
    if (TILE_ON(21)) slot(p->own_slot, p->own_many, &p->own, 0, 112, 1);
    for (int side = 0; side < 2; side++)
      for (int r = 0; r < 7; r++) {
        int price = p->price[side][r] + (r < GLASS ? TILE_ON(12) - TILE_ON(11) : TILE_ON(10) - TILE_ON(9));
        p->price[side][r] = (uint8_t)(price > 0 ? price : 0);
      }
  }
  p->stale = 0;
}
static Seat *city(Game *g, int i) {
  Seat *p = &g->seat[i];
  if (p->stale) refresh(g, p);
  return p;
}
const Seat *seat_at(Game *g, int i) { return city(g, i); }
/* A Leader's power, recruited or copied with the Courtesans Guild. */
static int led_by(const Seat *p, int c) {
  for (int k = 0; k < p->copies; k++) if (p->copied[k] == c) return 1;
  return in(p->has, c);
}

static void add_card(Seat *p, int c) { p->card[p->cards++] = (uint8_t)c, put(p->has, c), p->stale = 1; }
static void remove_card(Seat *p, int c) {
  drop(p->card, &p->cards, c);
  p->has[c >> 6] &= ~(1ull << (c & 63)), p->stale = 1;
}
static int level(const Seat *p) { return LEVEL[p->fleet[1]]; }
int naval_strength(Game *g, int i) {
  const Seat *p = city(g, i);
  return p->naval + NAVAL[p->fleet[0]] + 2 * (p->fleet[1] == NAVAL_END) + (p->fleet[2] == NAVAL_END);
}

/* ---- buying resources ---- */
enum { OWN, LEFT, RIGHT, BANK, FAR_LEFT, FAR_RIGHT, GOODS = 6 * SLOTS };
typedef struct {
  int units, slots, waivers, best, left, right, free, far[2];
  uint8_t unit[12], limit[2], got[2], wharf[2];
  uint8_t side[GOODS], makes[GOODS], many[GOODS], cut[GOODS];
  const uint8_t (*price)[7];
} Search;

static void offer(Search *s, int side, const uint8_t *makes, const uint8_t *many, int count) {
  for (int k = 0; k < count; k++) s->side[s->slots] = (uint8_t)side, s->makes[s->slots] = makes[k], s->many[s->slots] = many[k], s->cut[s->slots++] = 0;
}

/* Whether the goods on offer cover the units: for each set of resources, enough slots make one of them. */
static int covered(const Search *s) {
  uint8_t need[7] = {0}, kind[7];
  int kinds = 0;
  for (int k = 0; k < s->units; k++)
    if (!need[s->unit[k]]++) kind[kinds++] = s->unit[k];
  for (int set = 1; set < 1 << kinds; set++) {
    int makes = 0, want = -s->waivers, got[6] = {0};
    EACH(k, set) makes |= 1 << kind[k], want += need[kind[k]];
    for (int j = 0; j < s->slots; j++)
      if (s->makes[j] & makes) got[s->side[j]] += s->many[j];
    for (int far = 0; far < 2; far++)
      if (got[FAR_LEFT + far] > s->limit[far]) got[FAR_LEFT + far] = s->limit[far];
    if (want > got[0] + got[1] + got[2] + got[3] + got[4] + got[5]) return 0;
  }
  return 1;
}

/* The cheapest way (cheapest_payment in trade.py). */
static void buy(Search *s, int i, int total, int l, int r, int waived) {
  if (total >= s->best) return;
  if (i == s->units) {
    s->best = total, s->left = l, s->right = r;
    return;
  }
  const int good = s->unit[i];
  if (waived < s->waivers) buy(s, i + 1, total, l, r, waived + 1);
  uint8_t tried[GOODS / 6];
  int tries = 0;
  for (int j = 0; j < s->slots; j++) {
    if (!s->many[j] || !(s->makes[j] >> good & 1)) continue;
    int k = 0;
    while (k < tries && (s->makes[tried[k]] != s->makes[j] || s->side[tried[k]] != s->side[j])) k++;
    if (k < tries) continue;
    tried[tries++] = (uint8_t)j;
    const int side = s->side[j], add = side == OWN ? 0 : side == BANK ? 1 : s->price[side - 1][good];
    if (total + add >= s->best) continue;
    s->many[j]--;
    buy(s, i + 1, total + add, l + (side == LEFT ? add : 0), r + (side == RIGHT ? add : 0), waived);
    s->many[j]++;
  }
}

/* The first of all ways to split a purchase (payment_options in trade.py): the lowest total, then the least to the left. */
static void split(Search *s, int i, int total, int l, int r, int waived, int used) {
  if (total - s->wharf[0] - s->wharf[1] > s->best || (s->best == 0 && !s->left && !s->right)) return;
  if (i == s->units) {
    const int dl = s->wharf[0] && l, dr = s->wharf[1] && r;
    total -= dl + dr, l -= dl, r -= dr;
    if (total > s->best || (total == s->best && (l > s->left || (l == s->left && r >= s->right)))) return;
    s->best = total, s->left = l, s->right = r, s->far[0] = s->got[0], s->far[1] = s->got[1];
    s->free = (!l && used >> LEFT & 1) + (!r && used >> RIGHT & 1);
    return;
  }
  const int good = s->unit[i];
  if (waived < s->waivers) split(s, i + 1, total, l, r, waived + 1, used);
  uint8_t tried[GOODS / 6];
  int tries = 0;
  for (int j = 0; j < s->slots; j++) {
    if (!s->many[j] || !(s->makes[j] >> good & 1)) continue;
    int k = 0;
    while (k < tries && (s->makes[tried[k]] != s->makes[j] || s->side[tried[k]] != s->side[j] || s->cut[tried[k]] != s->cut[j])) k++;
    if (k < tries) continue;
    tried[tries++] = (uint8_t)j;
    const int side = s->side[j], far = side - FAR_LEFT;
    if (far >= 0 && s->got[far] >= s->limit[far]) continue;
    int add = side == OWN ? 0 : side >= BANK ? 1 : s->price[side - 1][good];
    if (s->cut[j] && add) add--;
    s->many[j]--;
    if (far >= 0) s->got[far]++;
    split(s, i + 1, total + add, l + (side == LEFT ? add : 0), r + (side == RIGHT ? add : 0), waived, used | 1 << side);
    if (far >= 0) s->got[far]--;
    s->many[j]++;
  }
}

/* What the units cost in trade. all: always look at every split, as a naval construction does. */
static Price trade(Game *g, int i, const uint8_t *needs, int units, int waivers, int all) {
  const Price none = {0, 0, 0, {0, 0}, 0}, never = {-1, 0, 0, {0, 0}, 0};
  if (!units) return none;
  const Seat *p = city(g, i), *near[2] = {city(g, L(i)), city(g, R(i))};
  const int cache = in(p->has, C_SMUGGLERS_CACHE), wharf[2] = {in(p->has, C_WEST_CLANDESTINE_WHARF), in(p->has, C_EAST_CLANDESTINE_WHARF)};
  const int cities = cache || wharf[0] || wharf[1], far = p->far[0] || p->far[1], every = all || cities || far;
  if (units <= waivers) return none;
  Search s;
  s.units = units, s.slots = 0, s.waivers = waivers, s.best = 999, s.left = s.right = s.free = 0, s.price = p->price;
  memset(s.far, 0, sizeof s.far), memset(s.got, 0, 2), memset(s.limit, 0, 2);
  s.wharf[0] = (uint8_t)wharf[0], s.wharf[1] = (uint8_t)wharf[1];
  offer(&s, OWN, p->own_slot, p->own_many, p->own);
  const int own = s.slots;
  offer(&s, LEFT, near[0]->sell_slot, near[0]->sell_many, near[0]->sells);
  if (cache && near[0]->board->start) s.cut[own] = 1;
  const int right = s.slots;
  offer(&s, RIGHT, near[1]->sell_slot, near[1]->sell_many, near[1]->sells);
  if (cache && near[1]->board->start) s.cut[right] = 1;
  if (p->bank) s.side[s.slots] = BANK, s.makes[s.slots] = 127, s.many[s.slots] = p->bank, s.cut[s.slots++] = 0;
  for (int k = 0; k < 2 && far; k++) {
    const int side = p->far_first ^ k;
    if (!p->far[side]) continue;
    const Seat *q = city(g, (i + (side ? g->n - 2 : 2)) % g->n);
    s.limit[side] = p->far[side];
    offer(&s, FAR_LEFT + side, q->sell_slot, q->sell_many, q->sells);
  }
  /* Catan's harbor swaps two equal resources for any one, so each such pair is one more way to pay. */
  uint8_t pair[SLOTS * SLOTS / 2][2];
  int pairs = 0, any = s.slots;
  if (p->harbor) {
    for (int a = 0; a < p->sells; a++)
      for (int b = a; b < p->sells; b++)
        if ((p->sell_slot[a] & p->sell_slot[b]) && (a != b || p->sell_many[a] > 1)) pair[pairs][0] = p->sell_slot[a], pair[pairs++][1] = p->sell_slot[b];
    if (pairs) { /* the harbor's own slot comes after the city's, where it is worth nothing at first */
      for (int j = s.slots++; j > own; j--) s.side[j] = s.side[j - 1], s.makes[j] = s.makes[j - 1], s.many[j] = s.many[j - 1], s.cut[j] = s.cut[j - 1];
      s.side[own] = OWN, s.makes[own] = 127, s.many[own] = 0, s.cut[own] = 0, any = own;
    }
  }
  Price best = never;
  for (int way = -1; way < pairs; way++) {
    int out[2] = {-1, -1};
    if (way >= 0) {
      for (int k = 0; k < 2; k++) {
        out[k] = 0;
        while (s.makes[out[k]] != pair[way][k] || !s.many[out[k]]) out[k]++;
        s.many[out[k]]--;
      }
      s.many[any] = 1;
    }
    s.best = best.cost < 0 ? 999 : best.cost, s.left = best.cost < 0 ? 99 : best.left, s.right = best.cost < 0 ? 99 : best.right;
    const int before[3] = {s.best, s.left, s.right};
    if (every) {
      memcpy(s.unit, needs, (size_t)units);
      if (covered(&s)) split(&s, 0, 0, 0, 0, 0, 0);
    } else {
      int supply[7] = {0}; /* the scarcest first, keeping the printed order of equals */
      for (int j = 0; j < s.slots; j++)
        if (s.many[j]) for (int m = s.makes[j]; m; m &= m - 1) supply[__builtin_ctz(m)] += s.many[j];
      for (int k = 0; k < units; k++) {
        int at = k;
        for (; at && supply[s.unit[at - 1]] > supply[needs[k]]; at--) s.unit[at] = s.unit[at - 1];
        s.unit[at] = needs[k];
      }
      if (covered(&s)) buy(&s, 0, 0, 0, 0, 0);
    }
    if (s.best != before[0] || s.left != before[1] || s.right != before[2])
      best = (Price){(int16_t)s.best, (int8_t)s.left, (int8_t)s.right, {(int8_t)s.far[0], (int8_t)s.far[1]}, (int8_t)s.free};
    if (way >= 0) s.many[out[0]]++, s.many[out[1]]++, s.many[any] = 0;
    if (!best.cost && !best.left && !best.right) break;
  }
  return best;
}

/* ---- prices ---- */
static int chained(Game *g, int i, int c) {
  return in(city(g, i)->chains, c) || (TILE_ON(7) && (in(city(g, L(i))->chains, c) || in(city(g, R(i))->chains, c)));
}
static int build_tax(const Game *g, int c, int chain) {
  const int color = CARD[c].color;
  return g->age * (((color == RED && TILE_ON(1)) || (color == BLUE && TILE_ON(6))) + (chain && TILE_ON(13)));
}
/* The Wonder stage that option k stands for, in board order. */
static const Stage *stage_option(const Seat *p, int k, int *slot_, int *form) {
  const int slots = p->board->slots, first = p->board->any_order ? 0 : p->stages, last = p->board->any_order ? slots : p->stages + 1;
  for (int s = first; s < last && s < slots; s++) {
    if (p->built >> s & 1) continue;
    if (k < p->forms[s]) {
      *slot_ = s, *form = k;
      return p->form[s][k];
    }
    k -= p->forms[s];
  }
  return 0;
}
static int stage_options(const Seat *p) {
  int k = 0, s, f;
  while (stage_option(p, k, &s, &f)) k++;
  return k;
}
static int cash_price(const Game *g, const Seat *p, int k) { /* Stevie */
  int s = 0, f = 0;
  const Stage *stage = stage_option(p, k, &s, &f);
  return (TILE_ON(15) ? 0 : stage->units) + stage->coins + g->age * TILE_ON(16);
}
/* What a card that is not free costs: the coins, and how many of its resources still have to be paid. */
static int coins_for(Game *g, int i, int c, int option, int *units) {
  const Card *card = &CARD[c];
  const Seat *p = city(g, i);
  int coins = card->coins;
  *units = card->units;
  if (card->color == WHITE) {
    if (!coins) coins = g->age;
    if (card->fx.stevie) coins = cash_price(g, p, option);
    coins -= p->leader_off + city(g, L(i))->leader_off_near + city(g, R(i))->leader_off_near;
    if (coins < 0) coins = 0;
  }
  coins += build_tax(g, c, 0);
  if ((card->color == BLUE && TILE_ON(8)) || (card->color == PURPLE && TILE_ON(23))) coins += *units, *units = 0;
  if (card->color == RED && TILE_ON(2)) *units = 0;
  return coins;
}
static Price total(const Seat *p, Price pay, int coins) {
  if (pay.cost < 0 || pay.cost + coins > p->coins) pay.cost = -1;
  else pay.cost = (int16_t)(pay.cost + coins);
  return pay;
}
static const Price FREE_OF_CHARGE = {0, 0, 0, {0, 0}, 0};

static Price card_price(Game *g, int i, int c, int option) {
  const Seat *p = city(g, i);
  const Card *card = &CARD[c];
  if (in(p->has, c)) return (Price){-1, 0, 0, {0, 0}, 0};
  const int chain = chained(g, i, c);
  if (chain || p->free_colors >> card->color & 1) return total(p, FREE_OF_CHARGE, build_tax(g, c, chain));
  int units;
  const int coins = coins_for(g, i, c, option, &units);
  if (coins > p->coins) return (Price){-1, 0, 0, {0, 0}, 0};
  return total(p, trade(g, i, card->needs, units, p->cheap[card->color], 0), coins);
}
static Price stage_price(Game *g, int i, const Stage *s) {
  const Seat *p = city(g, i);
  return total(p, trade(g, i, s->needs, TILE_ON(15) ? 0 : s->units, p->cheap[9], 0), s->coins + g->age * TILE_ON(16));
}

static int fleet_for(const Game *g, const Seat *p, int kind, int c) {
  if (!(g->modules & ARMADA) || (g->mode != PLAY && g->mode != LAST_CARD && g->mode != RECRUIT)) return -1;
  int track = 9;
  if (kind == STAGE) track = p->fleet_power & 16 ? 9 : YARD[g->yard[p - g->seat]].linked;
  else if (kind == BUILD || kind == FREE) track = TRACK[CARD[c].color];
  return track < 4 && p->fleet[track] < NAVAL_END ? track : -1;
}

int sailing(const Game *g, int i, Move m) { return m.kind == SELL ? 1 : fleet_for(g, &g->seat[i], m.kind, m.card); }

/* Every way to leave out some of the units, each sorted by name. */
static int without(const uint8_t *needs, int units, int count, uint8_t out[][8], int *keep) {
  uint8_t sorted[8], pick[8];
  int found = 0;
  for (int k = 0; k < units; k++) {
    int at = k;
    for (; at && RANK[sorted[at - 1]] > RANK[needs[k]]; at--) sorted[at] = sorted[at - 1];
    sorted[at] = needs[k];
  }
  *keep = units > count ? units - count : 0;
  for (int k = 0; k < *keep; k++) pick[k] = (uint8_t)k;
  while (1) {
    for (int k = 0; k < *keep; k++) out[found][k] = sorted[pick[k]];
    int k = 0;
    while (k < found && memcmp(out[k], out[found], (size_t)*keep)) k++;
    found += k == found;
    for (k = *keep - 1; k >= 0 && pick[k] == units - *keep + k;) k--;
    if (k < 0) return found;
    for (pick[k]++; ++k < *keep;) pick[k] = (uint8_t)(pick[k - 1] + 1);
  }
}

/* A build and its naval construction, paid together. */
static Price sail_price(Game *g, int i, int kind, int c, const Stage *stage) {
  const Seat *p = city(g, i);
  const int track = fleet_for(g, p, kind, c);
  const Price never = {-1, 0, 0, {0, 0}, 0};
  if (track < 0) return never;
  const uint8_t *needs = 0, *step = YARD[g->yard[i]].step[track][p->fleet[track]];
  int units = 0, waivers = 0, coins;
  if (kind == STAGE) coins = stage->coins + g->age * TILE_ON(16), units = TILE_ON(15) ? 0 : stage->units, needs = stage->needs, waivers = p->cheap[9];
  else if (kind == FREE) coins = build_tax(g, c, 0);
  else if (chained(g, i, c) || p->free_colors >> CARD[c].color & 1) coins = build_tax(g, c, chained(g, i, c));
  else coins = coins_for(g, i, c, 0, &units), needs = CARD[c].needs, waivers = p->cheap[CARD[c].color];
  coins += step[0];
  if (coins > p->coins) return never;
  uint8_t sea[4][8], land[40][8], both[12];
  int at_sea = 0, on_land, seas = 1;
  if (!step[0]) {
    uint8_t goods[2];
    int n = 0;
    for (int k = 1; k < 3; k++) if (step[k]) goods[n++] = (uint8_t)__builtin_ctz(step[k]);
    seas = without(goods, n, p->fleet_discount, sea, &at_sea);
  }
  const int lands = without(needs, units, waivers, land, &on_land);
  Price best = never;
  for (int a = 0; a < seas; a++)
    for (int b = 0; b < lands; b++) {
      int n = on_land;
      memcpy(both, land[b], (size_t)on_land);
      for (int k = 0; k < at_sea; k++) { /* next to the same resource, if there is one */
        int at = n;
        for (int q = 0; q < n; q++) if (both[q] == sea[a][k]) at = q + 1;
        memmove(both + at + 1, both + at, (size_t)(n - at));
        both[at] = sea[a][k], n++;
      }
      const Price pay = trade(g, i, both, n, 0, 1);
      if (pay.cost < 0 || pay.cost + coins > p->coins) continue;
      if (best.cost < 0 || pay.cost < best.cost || (pay.cost == best.cost && (pay.left < best.left || (pay.left == best.left && pay.right < best.right)))) best = pay;
    }
  return total(p, best, coins);
}

static int olympia(const Game *g, const Seat *p, int c) {
  return ((p->olympia & 1) && !p->color[CARD[c].color]) || ((p->olympia & 2) && !g->turn) || ((p->olympia & 4) && g->turn == g->last_turn);
}
static int free_build(Game *g, int i, int c, const Price *pay) {
  const Seat *p = city(g, i);
  const int tax = build_tax(g, c, 0), color = CARD[c].color;
  if (in(p->has, c) || color == WHITE || tax > p->coins) return 0;
  if ((g->options & TEAMS) && chained(g, i, c)) return 0;
  if (p->olympia && olympia(g, p, c)) return 1;
  if (color == BLACK && !p->free_used && led_by(p, C_CALIGULA)) return 1;
  if (p->free_builds <= p->free_used) return 0;
  return pay->cost < 0 || pay->cost > tax;
}
static int can_join(const Game *g, const Seat *p) {
  return (g->modules & EDIFICE) && g->age && !g->state[g->age - 1] && g->pawns[g->age - 1] && !(p->joined >> g->age & 1);
}
static int can_freeze(Game *g, int i) {
  const Seat *p = city(g, i);
  return p->freeze && !p->froze && g->mode == PLAY && g->turn < g->last_turn;
}

/* ---- the moves of a seat ---- */
int moves(Game *g, int i, Move *out, Price *price) {
  Seat *p = city(g, i);
  int n = 0;
#define MOVE(kind_, card_, option_, flags_, cost_) \
  (price[n] = cost_, out[n++] = (Move){kind_, (uint8_t)(card_), (uint8_t)(option_), flags_})
  const Price none = FREE_OF_CHARGE;
  switch (g->ask) {
    case DRAFT: case TILE:
      for (int k = 0; k < p->held; k++) MOVE(PICK, p->hand[k], 0, 0, none);
      return n;
    case LOSS:
      for (int k = p->loss < p->coins ? p->loss : p->coins; k >= 0; k--) MOVE(PICK, k, 0, 0, none);
      return n;
    case PICK_WAR: case PICK_NAVAL:
      MOVE(PICK, 0, 0, 0, none), MOVE(PICK, 1, 0, 0, none);
      return n;
    case FROM_DISCARDS:
      for (int c = 0; c < CARDS; c++)
        if (g->discards[c] && !in(p->has, c) && build_tax(g, c, 0) <= p->coins) MOVE(FREE, c, 0, 0, total(p, none, build_tax(g, c, 0)));
      MOVE(SKIP, 0, 0, 0, none);
      return n;
    case RECRUIT: case PLAY: case LAST_CARD: case EXTRA_LEADER: break;
    default:
      for (int k = 0; k < g->picks[i]; k++) MOVE(PICK, g->pick[i][k], 0, 0, none);
      if (g->ask == PICK_STAGE && !g->given) MOVE(SKIP, 0, 0, 0, none);
      return n;
  }
  const int play = g->ask != EXTRA_LEADER, own = g->ask == PLAY || g->ask == LAST_CARD, cards = own ? p->held : p->leaders;
  const uint8_t *hand = own ? p->hand : p->leader;
  const Stage *stage[16];
  Price build_stage[16], sail_stage[16];
  int stages = 0, s, f;
  while (stages < 16 && (stage[stages] = stage_option(p, stages, &s, &f))) {
    if (play) build_stage[stages] = stage_price(g, i, stage[stages]), sail_stage[stages] = build_stage[stages].cost < 0 ? build_stage[stages] : sail_price(g, i, STAGE, 0, stage[stages]);
    stages++;
  }
  const int join = play && can_join(g, p) ? PROJECT[g->project[g->age - 1]].cost : -1, sells = (g->modules & ARMADA) && p->fleet[1] < NAVAL_END;
  uint64_t seen[4] = {0, 0, 0, 0};
  for (int k = 0; k < cards; k++) {
    const int c = hand[k];
    if (in(seen, c)) continue;
    put(seen, c);
    if (CARD[c].fx.stevie) {
      for (int o = 0; o < stages; o++) {
        const Price pay = card_price(g, i, c, o);
        if (pay.cost >= 0) MOVE(BUILD, c, o, 0, pay);
      }
    } else {
      const Price pay = card_price(g, i, c, 0);
      if (pay.cost >= 0) {
        MOVE(BUILD, c, 0, 0, pay);
        if (play) {
          const Price sail = sail_price(g, i, BUILD, c, 0);
          if (sail.cost >= 0) MOVE(BUILD, c, 0, SAIL, sail);
        }
      }
      if (play && free_build(g, i, c, &pay)) {
        MOVE(FREE, c, 0, 0, total(p, none, build_tax(g, c, 0)));
        const Price sail = sail_price(g, i, FREE, c, 0);
        if (sail.cost >= 0) MOVE(FREE, c, 0, SAIL, sail);
      }
    }
    if (!play) continue;
    for (int o = 0; o < stages; o++) {
      if (build_stage[o].cost < 0) continue;
      MOVE(STAGE, c, o, 0, build_stage[o]);
      if (join >= 0 && build_stage[o].cost + join <= p->coins) MOVE(STAGE, c, o, JOIN, build_stage[o]);
      if (sail_stage[o].cost >= 0) MOVE(STAGE, c, o, SAIL, sail_stage[o]);
    }
    MOVE(SELL, c, 0, 0, none);
    if (sells) MOVE(SELL, c, 0, SAIL, none);
    for (int t = 0; t < p->tiles; t++) MOVE(LAY, c, p->tile[t], 0, none);
  }
  if (!play) MOVE(SKIP, 0, 0, 0, none);
  if (can_freeze(g, i))
    for (int k = 0, plain = n; k < plain; k++) price[n] = price[k], out[n] = out[k], out[n++].flags |= FREEZE;
#undef MOVE
  return n;
}

/* ---- what builds do ---- */
static int metric(Game *g, int i, const Tally *t) {
  const Seat *p = city(g, i);
  int sum = 0;
  switch (t->what) {
    case 1: EACH(k, t->colors) sum += p->color[k]; return sum;
    case 2: return p->stages;
    case 3: return p->token[0];
    case 4: return p->token[0] + p->token[1] + p->token[2] + p->token[3];
    case 5: return t->value ? p->token[(t->value + 1) / 2] : p->token[1] + p->token[2] + p->token[3];
    case 6: return p->coins / 3;
    default:
      for (int k = 0; k < p->cards; k++) {
        const Card *c = &CARD[p->card[k]];
        if (t->colors >> c->color & 1) for (int s = 0; s < c->fx.slots; s++) sum += (c->fx.makes[s] & t->good) != 0;
      }
      return sum;
  }
}
static int in_scope(const Game *g, int i, int scope) { /* own, neighbors, both, all others */
  const int me = 1 << i, near = 1 << L(i) | 1 << R(i);
  return scope == 1 ? me : scope == 2 ? near : scope == 3 ? me | near : EVERYONE & ~me;
}
static int tally(Game *g, int i, const Tally *t) {
  int sum = 0;
  EACH(k, in_scope(g, i, t->scope)) sum += metric(g, k, t);
  return sum;
}

static void gain(Game *g, int i, int amount) {
  Seat *p = &g->seat[i];
  const int stamp = (g->age * 16 + g->turn) * 32 + g->mode + 1;
  if (amount && p->bonus_stamp != stamp && led_by(p, C_BERENICE)) amount++, p->bonus_stamp = stamp;
  p->coins = (int16_t)(p->coins + amount);
}
static int income(Game *g, int i, const Fx *f) {
  int sum = f->coins;
  for (int k = 0; k < f->tallies; k++) if (f->tally[k].coins) sum += f->tally[k].coins * tally(g, i, &f->tally[k]);
  return sum;
}
static void queue(Game *g, int i, const Fx *f, int plunder) { g->pend[g->pending++] = (Pending){f, (uint8_t)i, (uint8_t)plunder}; }
/* What some Leaders do at once, recruited or copied. */
static void lead(Game *g, int i, int c) {
  if (c == C_NITOCRIS) g->seat[i].token[g->age]++, gain(g, i, city(g, i)->nero);
  if (c == C_TELESILLA) g->telesilla = i + 1;
  if (c == C_ARSINOE) queue(g, i, 0, g->age);
}

static void advance(Game *g, int i, int track) {
  Seat *p = city(g, i);
  if (p->fleet[track] >= NAVAL_END) return;
  const int space = ++p->fleet[track];
  gain(g, i, p->fleet_income);
  if (track == 1) {
    gain(g, i, FLEET_COINS[space]);
    if (TAX[space]) g->tax[i] = TAX[space];
  }
  if (track == 3 && EXPLORE[space]) g->explorer[g->explorers][0] = EXPLORE[space], g->explorer[g->explorers++][1] = (uint8_t)i;
}

enum { PRIORITY = 2, OWN_STAGE = -1, COPIED_STAGE = 2, FROM_CARD = 3, FROM_COPY = 4 };
static void activate(Game *g, int i, const Fx *f, int source);

static void settle_island(Game *g, int i, int k) {
  Seat *p = &g->seat[i];
  p->isle[p->isles++] = (uint8_t)k, p->stale = 1;
  activate(g, i, &ISLE[k].fx, OWN_STAGE);
}
static void reward(Game *g, int i, int age) {
  Seat *p = &g->seat[i];
  p->reward[p->rewards++] = g->project[age - 1], p->stale = 1;
  activate(g, i, &PROJECT[g->project[age - 1]].fx, OWN_STAGE);
}
static void take_pawn(Game *g, int i, int age) {
  g->seat[i].pawns[age - 1]++;
  if ((g->modules & EDIFICE) && g->state[age - 1] == 1) reward(g, i, age);
}

static void activate(Game *g, int i, const Fx *f, int source) {
  Seat *p = &g->seat[i];
  if (g->modules & ARMADA) {
    if (f->fleet) advance(g, i, f->fleet - 1);
    else if (f->moves) p->wave[p->waves++] = f->moves;
    if (f->board) g->seat[(i + f->board + g->n) % g->n].boarded |= (uint8_t)(1 << i);
    if (f->pirates) g->pirates[i]++;
    if (f->island && g->isles[f->island - 1]) settle_island(g, i, g->isle[f->island - 1][--g->isles[f->island - 1]]);
  }
  if (f->coins || f->tallies) {
    if (g->collecting) g->payout[g->payouts].fx = f, g->payout[g->payouts++].seat = (uint8_t)i;
    else gain(g, i, income(g, i, f));
  }
  if (!f->special) return;
  if (f->discard) p->discard[(source == OWN_STAGE ? f->discard_order : source) + PRIORITY]++;
  p->war_choice |= f->war_choice, p->bury += f->bury, p->recruit += f->recruit, p->copy_leader += f->copy_leader, p->swap += f->swap;
  if (f->pawn) take_pawn(g, i, f->pawn);
  for (int k = 0; k < f->draw_leaders && g->box; k++) p->leader[p->leaders++] = g->leader_box[--g->box];
  if (f->debt || f->plunder || f->grant || f->per || f->diplomacy || f->token || f->cash_defeats) queue(g, i, f, 0);
}

static void build_income(Game *g, int i, int color, int chain, const Price *pay) { /* color < 0: a Wonder stage */
  const Seat *p = city(g, i);
  int sum = p->income_trade ? p->income_trade * ((pay->left > 0) + (pay->right > 0) + pay->free) : 0;
  if (color >= 0) sum += p->income_color[color];
  if (chain) sum += p->income_chain + g->age * TILE_ON(14);
  gain(g, i, sum + g->age * (color == BLUE && TILE_ON(5)) + 5 * (color == PURPLE && TILE_ON(24)));
}
static void build_stage(Game *g, int i, int option, int under, const Price *pay) {
  Seat *p = &g->seat[i];
  int s = 0, f = 0;
  const Stage *stage = stage_option(p, option, &s, &f);
  p->stage_slot[p->stages] = (uint8_t)s, p->stage_form[p->stages] = (uint8_t)f, p->under[p->stages++] = CARD[under].color;
  p->built |= (uint8_t)(1 << s), p->stale = 1;
  if (led_by(p, C_OCTAVIA)) gain(g, i, 2), queue(g, i, 0, 1);
  if (city(g, i)->fleet_power & 16) p->wave[p->waves++] = 1;
  activate(g, i, &stage->fx, p->board->copy[s][0] ? COPIED_STAGE : OWN_STAGE);
  build_income(g, i, -1, 0, pay);
}

static void pay_for(Game *g, int i, const Price *pay) {
  g->seat[i].coins = (int16_t)(g->seat[i].coins - pay->cost);
  g->seat[L(i)].coins = (int16_t)(g->seat[L(i)].coins + pay->left), g->seat[R(i)].coins = (int16_t)(g->seat[R(i)].coins + pay->right);
  if (pay->far[0]) g->seat[(i + 2) % g->n].coins = (int16_t)(g->seat[(i + 2) % g->n].coins + pay->far[0]);
  if (pay->far[1]) g->seat[(i + g->n - 2) % g->n].coins = (int16_t)(g->seat[(i + g->n - 2) % g->n].coins + pay->far[1]);
}

static void lose(Game *g, int i, int amount) { /* with Cities the player may take debt instead, see settle() */
  Seat *p = &g->seat[i];
  if (g->modules & CITIES) p->loss = (int16_t)(p->loss + amount);
  else p->coins = (int16_t)(p->coins - (amount < p->coins ? amount : p->coins));
}

static void flush(Game *g) { /* what builds do to others: gains, then losses */
  for (int k = 0; k < g->pending; k++) {
    const Fx *f = g->pend[k].fx;
    const int i = g->pend[k].seat;
    Seat *p = &g->seat[i];
    if (!f) continue;
    if (f->debt) EACH(j, in_scope(g, i, f->debt_scope)) g->seat[j].debt = (int16_t)(g->seat[j].debt + f->debt);
    p->diplomacy += f->diplomacy;
    if (f->grant) EACH(j, in_scope(g, i, f->grant_scope)) gain(g, j, f->grant);
    if (f->token) p->token[(f->token + 1) / 2]++, gain(g, i, city(g, i)->nero);
    if (f->cash_defeats) gain(g, i, (f->cash_defeats - 1) * p->token[0]), p->token[0] = 0;
  }
  for (int k = 0; k < g->pending; k++) {
    const Fx *f = g->pend[k].fx;
    const int i = g->pend[k].seat;
    if (!f) EACH(j, EVERYONE & ~(1 << i)) lose(g, j, g->pend[k].plunder);
    if (!f) continue;
    if (f->plunder) EACH(j, in_scope(g, i, f->plunder_scope)) lose(g, j, f->plunder);
    if (f->per) {
      const Tally t = {.what = f->per_what};
      EACH(j, in_scope(g, i, f->per_scope)) lose(g, j, f->per * metric(g, j, &t));
    }
  }
  g->pending = 0;
  if (g->telesilla) {
    const int i = g->telesilla - 1;
    for (int j = 0; j < g->n; j++) {
      uint8_t *t = g->seat[j].token;
      if (j == i) t[0] = 0;
      else if (t[1] || t[2] || t[3]) {
        const int kinds = (t[1] > 0) << 1 | (t[2] > 0) << 2 | (t[3] > 0) << 3;
        if (kinds & (kinds - 1)) g->token_choice[j] = (uint8_t)kinds;
        else t[__builtin_ctz((unsigned)kinds)]--;
      }
    }
    g->telesilla = 0;
  }
}

static void finish_projects(Game *g) {
  if (!(g->modules & EDIFICE)) return;
  for (int a = 0; a < 3; a++)
    if (!g->state[a] && !g->pawns[a]) {
      g->state[a] = 1;
      uint8_t held[SEATS];
      for (int i = 0; i < g->n; i++) held[i] = g->seat[i].pawns[a];
      for (int i = 0; i < g->n; i++) while (held[i]--) reward(g, i, a + 1);
    }
}

/* The answers of these seats, at the same time. gift: a card that costs nothing (Wil). */
static void resolve(Game *g, int seats, int gift) {
  Price pay[SEATS];
  EACH(i, seats) {
    const Move *a = &g->answer[i];
    int s, f;
    pay[i] = FREE_OF_CHARGE;
    if (a->flags & FREEZE) g->seat[i].froze = g->frozen_hands = 1;
    if (gift || a->kind == SELL || a->kind == LAY) continue;
    const Stage *stage = a->kind == STAGE ? stage_option(&g->seat[i], a->option, &s, &f) : 0;
    if (a->flags & SAIL) pay[i] = sail_price(g, i, a->kind, a->card, stage);
    else if (a->kind == BUILD) pay[i] = card_price(g, i, a->card, a->option);
    else if (a->kind == STAGE) pay[i] = stage_price(g, i, stage);
    else pay[i].cost = (int16_t)build_tax(g, a->card, 0);
  }
  g->collecting = 1, g->payouts = 0;
  EACH(i, seats) {
    const Move *a = &g->answer[i];
    Seat *p = &g->seat[i];
    const int c = a->card, color = CARD[c].color, fleet = a->flags & SAIL ? fleet_for(g, city(g, i), a->kind, c) : -1;
    if (g->mode == PLAY || g->mode == LAST_CARD) { if (!gift) drop(p->hand, &p->held, c); }
    else if (g->mode == RECRUIT || g->mode == EXTRA_LEADER) drop(p->leader, &p->leaders, c);
    if (a->kind == BUILD) {
      const int chain = chained(g, i, c);
      pay_for(g, i, &pay[i]);
      add_card(p, c);
      lead(g, i, c);
      activate(g, i, &CARD[c].fx, c == C_SOLOMON ? -2 : FROM_CARD);
      build_income(g, i, color, chain, &pay[i]);
      if (CARD[c].fx.stevie) build_stage(g, i, a->option, c, &pay[i]);
    } else if (a->kind == STAGE) {
      pay_for(g, i, &pay[i]);
      build_stage(g, i, a->option, c, &pay[i]);
      if (a->flags & JOIN) {
        const int at = g->age - 1;
        p->coins = (int16_t)(p->coins - PROJECT[g->project[at]].cost), p->joined |= (uint8_t)(1 << g->age);
        if (g->pawns[at]) g->pawns[at]--;
        take_pawn(g, i, g->age);
      }
    } else if (a->kind == FREE) {
      if (g->mode == FROM_DISCARDS) g->discards[c]--;
      else if (!olympia(g, city(g, i), c)) p->free_used++;
      pay_for(g, i, &pay[i]);
      add_card(p, c);
      activate(g, i, &CARD[c].fx, FROM_CARD);
      build_income(g, i, color, 0, &FREE_OF_CHARGE);
    } else {
      if (a->kind == LAY) {
        drop(p->tile, &p->tiles, a->option);
        p->laid++, g->laid[g->tiles_down++] = a->option;
        gain(g, i, city(g, i)->tile_coins);
      } else if (a->flags & SAIL) advance(g, i, 1);
      else gain(g, i, 3);
      if (color != WHITE) g->discards[c]++;
    }
    if (fleet >= 0) advance(g, i, fleet);
  }
  g->collecting = 0;
  for (int k = 0; k < g->payouts; k++) gain(g, g->payout[k].seat, income(g, g->payout[k].seat, g->payout[k].fx));
  finish_projects(g);
  flush(g);
}

static void raise_tower(Game *g) {
  if (!g->tiles_down) return;
  for (int a = 1; a < g->tiles_down; a++)
    for (int b = a; b && g->laid[b - 1] > g->laid[b]; b--) {
      const uint8_t t = g->laid[b];
      g->laid[b] = g->laid[b - 1], g->laid[b - 1] = t;
    }
  for (int k = 0; k < g->tiles_down; k++) g->tower[g->placed++] = g->laid[k];
  g->tiles_down = 0, g->tiles = 0;
  const int show = g->n <= 4 ? 3 : 4;
  for (int k = g->placed > show ? g->placed - show : 0; k < g->placed; k++) g->tiles |= 1u << g->tower[k];
  for (int i = 0; i < g->n; i++) g->seat[i].stale = 1;
}

static void conflict(Game *g) {
  const int value = g->age - TILE_ON(19), lost = 1 + TILE_ON(22); /* value: which victory token, 0 for none */
  int strength[SEATS], active[SEATS], m = 0;
  uint8_t fights[SEATS][SEATS] = {{0}}; /* tokens each pair fights for */
  for (int i = 0; i < g->n; i++) {
    strength[i] = city(g, i)->shields;
    if (g->seat[i].diplomacy) g->seat[i].diplomacy--;
    else active[m++] = i;
  }
  if (g->options & TEAMS) {
    int away = EVERYONE;
    for (int k = 0; k < m; k++) away &= ~(1 << active[k]);
    for (int i = 1; i < g->n; i += 2) fights[i][L(i)] = fights[L(i)][i] = (uint8_t)(!(away >> i & 1) + !(away >> L(i) & 1));
  } else
    for (int k = 0; k < m; k++) {
      const int i = active[k], j = active[(k + 1) % m];
      if (i != j) fights[i][j] = fights[j][i] = 1;
    }
  for (int i = 0; i < g->n; i++)
    EACH(j, g->seat[i].boarded) if (i != j) fights[i][j]++, fights[j][i] = fights[i][j]; /* neighbors by diplomacy fight twice */
  for (int i = 0; i < g->n; i++)
    for (int j = 0; j < g->n; j++) {
      const int tokens = fights[i][j];
      if (!tokens) continue;
      if (strength[i] > strength[j]) {
        if (value) g->seat[i].token[value] = (uint8_t)(g->seat[i].token[value] + tokens), gain(g, i, tokens * city(g, i)->nero);
      } else if (strength[i] < strength[j]) {
        Seat *loser = &g->seat[city(g, i)->redirect ? j : i];
        loser->token[0] = (uint8_t)(loser->token[0] + lost * tokens);
      }
    }
}

static void naval_conflict(Game *g, int fleet) {
  int strength[SEATS], best = -1, second = -1, least = 999, first = 0, next = 0;
  EACH(i, fleet) {
    const int s = strength[i] = naval_strength(g, i);
    if (s > best) second = best, best = s;
    else if (s < best && s > second) second = s;
    if (s < least) least = s;
  }
  if (best == least || !fleet) return;
  EACH(i, fleet) first += strength[i] == best, next += strength[i] == second;
  EACH(i, fleet) {
    int won = 0;
    if (strength[i] == least) won -= g->age;
    if (strength[i] == best) won += first > 1 ? 2 * g->age - 1 : 2 * g->age + 1;
    else if (strength[i] == second && second != least && first == 1 && next == 1) won += 2 * g->age - 1;
    g->seat[i].naval_points = (int16_t)(g->seat[i].naval_points + won);
  }
}

/* ---- the turn, as routines that stop at every decision and go on from there ---- */
enum { GAME, AGE, RECRUITING, SETTLE, END_TURN, FLEETS, POWERS, SWAP, TOLL };
#define BEGIN switch (f->at) { case 0:
#define END } g->depth--; return 0;
#define STOP(id) do { f->at = id; return 1; case id:; } while (0)
#define CALL(id, routine_) do { f->at = id; g->frame[g->depth++] = (Frame){.routine = routine_}; return 0; case id:; } while (0)
/* A question whose answer the engine reads itself: afterwards it plays on as in a normal turn. */
#define CHOOSE(id, kind) do { ask(g, kind); STOP(id); g->mode = PLAY; } while (0)

static void ask(Game *g, int kind) { g->ask = g->mode = (uint8_t)kind; }
static void pick(Game *g, int i, int value) { g->pick[i][g->picks[i]++] = (uint8_t)value; }
static void nobody(Game *g) { g->asked = 0, memset(g->picks, 0, sizeof g->picks); }

static void pass(Game *g, int left) {
  uint8_t hand[SEATS][HAND], held[SEATS];
  for (int i = 0; i < g->n; i++) memcpy(hand[i], g->seat[i].hand, HAND), held[i] = g->seat[i].held;
  for (int i = 0; i < g->n; i++) {
    Seat *to = &g->seat[left ? L(i) : R(i)];
    memcpy(to->hand, hand[i], HAND), to->held = held[i];
  }
}

static int settle(Game *g, Frame *f) {
  BEGIN
  nobody(g);
  for (int i = 0; i < g->n; i++)
    if (g->token_choice[i]) {
      EACH(k, g->token_choice[i]) pick(g, i, 2 * k - 1);
      g->asked |= (uint8_t)(1 << i), g->token_choice[i] = 0;
    }
  if (g->asked) {
    ask(g, RETURN_TOKEN);
    STOP(1);
    EACH(i, g->asked) g->seat[i].token[(g->answer[i].card + 1) / 2]--;
  }
  nobody(g);
  for (int i = 0; i < g->n; i++) {
    Seat *p = &g->seat[i];
    if (!p->loss) continue;
    if (p->coins > 0) g->asked |= (uint8_t)(1 << i);
    else p->debt = (int16_t)(p->debt + p->loss), p->loss = 0;
  }
  if (g->asked) {
    ask(g, LOSS);
    STOP(2);
    EACH(i, g->asked) {
      Seat *p = &g->seat[i];
      const int paid = g->answer[i].card;
      p->coins = (int16_t)(p->coins - paid), p->debt = (int16_t)(p->debt + p->loss - paid), p->loss = 0;
    }
  }
  END
}

static int waves(const Game *g) {
  for (int i = 0; i < g->n; i++) if (g->seat[i].waves) return 1;
  return 0;
}

static int fleets(Game *g, Frame *f) { /* free moves of a fleet of choice, then the islands */
  BEGIN
  while (waves(g) || g->explorers) {
    for (int i = 0; i < g->n; i++) {
      Seat *p = &g->seat[i];
      g->moved[i] = 0, g->wave[i] = 0;
      if (p->waves) {
        g->wave[i] = p->wave[0];
        for (int k = 1; k < p->waves; k++) p->wave[k - 1] = p->wave[k];
        p->waves--;
      }
    }
    while (1) {
      nobody(g);
      for (int i = 0; i < g->n; i++) {
        if (!g->wave[i]) continue;
        for (int t = 0; t < 4; t++) if (g->seat[i].fleet[t] < NAVAL_END && !(g->moved[i] >> t & 1)) pick(g, i, t);
        if (g->picks[i]) g->asked |= (uint8_t)(1 << i);
      }
      if (!g->asked) break;
      CHOOSE(1, PICK_FLEET);
      EACH(i, g->asked) g->wave[i]--, g->moved[i] |= (uint8_t)(1 << g->answer[i].card), advance(g, i, g->answer[i].card);
    }
    if (waves(g)) continue;
    /* Those who arrived before the choices below bring more explorers wait for the next round. */
    memcpy(g->sent, g->explorer, sizeof g->sent), g->sents = g->explorers, g->explorers = 0;
    for (f->a = 1; f->a <= 3; f->a++) {
      nobody(g);
      memset(g->offers, 0, sizeof g->offers);
      f->b = 0;
      for (int k = 0; k < g->sents; k++) f->b += g->sent[k][0] == f->a;
      if (!f->b) continue;
      {
        const int left = g->isles[f->a - 1], share = f->b > 1 ? left / f->b : left < 4 ? left : 4;
        if (!share) continue;
        for (int k = 0; k < g->sents; k++) {
          const int i = g->sent[k][1];
          if (g->sent[k][0] != f->a) continue;
          for (int s = 0; s < share; s++) g->offer[i][g->offers[i]++] = g->isle[f->a - 1][--g->isles[f->a - 1]], pick(g, i, g->offer[i][s]);
          g->asked |= (uint8_t)(1 << i);
        }
      }
      CHOOSE(2, PICK_ISLAND);
      EACH(i, g->asked) drop(g->offer[i], &g->offers[i], g->answer[i].card), settle_island(g, i, g->answer[i].card);
      for (int k = 0; k < g->sents; k++)
        if (g->sent[k][0] == f->a)
          for (int s = 0, i = g->sent[k][1]; s < g->offers[i]; s++) g->isle[f->a - 1][g->isles[f->a - 1]++] = g->offer[i][s];
      shuffle(&g->rng, g->isle[f->a - 1], g->isles[f->a - 1]);
    }
  }
  END
}

static int copyable(Game *g, int i, int c) {
  const Seat *p = city(g, i);
  if (CARD[c].fx.stevie) {
    for (int k = stage_options(p) - 1; k >= 0; k--) if (cash_price(g, p, k) <= p->coins) return 1;
    return 0;
  }
  return !CARD[c].fx.freeze;
}
static int in_discards(const Game *g, const Seat *p) {
  for (int c = 0; c < CARDS; c++) if (g->discards[c] && !in(p->has, c)) return 1;
  return 0;
}

static int powers(Game *g, Frame *f) {
  BEGIN
  do {
    f->b = 0; /* whether anything happened, which can owe more */
    while (1) {
      int who = -1, first = 0;
      for (int k = 0; k < 7 && who < 0; k++)
        for (int i = 0; i < g->n && who < 0; i++) if (g->seat[i].discard[k]) who = i, first = k;
      if (who < 0) break;
      f->a = (uint8_t)who;
      if (!in_discards(g, &g->seat[who])) {
        memset(g->seat[who].discard, 0, 7);
        continue;
      }
      g->seat[who].discard[first]--;
      nobody(g), g->asked = (uint8_t)(1 << who), ask(g, FROM_DISCARDS);
      STOP(1);
      if (g->answer[f->a].kind == SKIP) continue;
      resolve(g, g->asked, 0);
      CALL(2, SETTLE);
      f->b = 1;
    }
    for (f->a = 0; f->a < g->n; f->a++) {
#define ME (&g->seat[f->a])
      while (ME->bury) {
        ME->bury--, nobody(g);
        for (int k = 0; k < ME->cards; k++) if (CARD[ME->card[k]].color == WHITE) pick(g, f->a, ME->card[k]);
        if (!g->picks[f->a]) continue;
        g->asked = (uint8_t)(1 << f->a), ask(g, BURY_LEADER);
        STOP(3);
        remove_card(ME, g->answer[f->a].card), ME->buried_card[ME->buried++] = g->answer[f->a].card, f->b = 1;
      }
      while (ME->copy_leader) {
        ME->copy_leader--, nobody(g);
        for (int side = 0; side < 2; side++) {
          const Seat *q = &g->seat[side ? R(f->a) : L(f->a)];
          for (int k = 0; k < q->cards; k++) if (CARD[q->card[k]].color == WHITE && copyable(g, f->a, q->card[k])) pick(g, f->a, q->card[k]);
        }
        if (!g->picks[f->a]) continue;
        g->asked = (uint8_t)(1 << f->a), ask(g, COPY_LEADER);
        STOP(4);
        ME->copied[ME->copies++] = g->answer[f->a].card, ME->stale = 1;
        lead(g, f->a, g->answer[f->a].card);
        activate(g, f->a, &CARD[g->answer[f->a].card].fx, FROM_COPY);
        if (CARD[g->answer[f->a].card].fx.stevie) {
          nobody(g), g->given = 0;
          for (int k = 0; k < stage_options(ME); k++) if (cash_price(g, ME, k) <= ME->coins) pick(g, f->a, k);
          g->asked = (uint8_t)(1 << f->a);
          CHOOSE(5, PICK_STAGE);
          if (g->answer[f->a].kind != SKIP) {
            ME->coins = (int16_t)(ME->coins - cash_price(g, ME, g->answer[f->a].card));
            build_stage(g, f->a, g->answer[f->a].card, C_COURTESANS_GUILD, &FREE_OF_CHARGE);
          }
        }
        flush(g);
        CALL(6, SETTLE);
        f->b = 1;
      }
      while (ME->swap) {
        ME->swap--, g->swapper = f->a;
        CALL(7, SWAP);
        f->b = 1;
      }
      while (ME->recruit) {
        ME->recruit--, nobody(g), g->mode = EXTRA_LEADER;
        {
          int can = 0;
          for (int k = 0; k < ME->leaders && !can; k++) {
            const int c = ME->leader[k], ways = CARD[c].fx.stevie ? stage_options(ME) : 1;
            for (int o = 0; o < ways; o++) can |= card_price(g, f->a, c, o).cost >= 0;
          }
          if (!can) continue;
        }
        g->asked = (uint8_t)(1 << f->a), ask(g, EXTRA_LEADER);
        STOP(8);
        if (g->answer[f->a].kind == SKIP) continue;
        resolve(g, g->asked, 0);
        CALL(9, SETTLE);
        f->b = 1;
      }
#undef ME
    }
  } while (f->b);
  g->mode = PLAY;
  END
}

static int swap(Game *g, Frame *f) { /* Wil. f->a: the card taken */
  const int me = g->swapper;
  BEGIN
  nobody(g), g->given = 0;
  for (int j = 0; j < g->n; j++)
    if (j != me && g->seat[j].leaders && !((g->options & TEAMS) && j == (me ^ 1))) {
      for (int k = 0; k < g->seat[j].leaders; k++) pick(g, j, g->seat[j].leader[k]);
      g->asked |= (uint8_t)(1 << j);
    }
  g->givers = g->asked;
  if (g->asked) {
    CHOOSE(1, GIVE_LEADER);
    EACH(j, g->asked) drop(g->seat[j].leader, &g->seat[j].leaders, g->answer[j].card), g->gift[g->given++] = g->answer[j].card;
    nobody(g);
    for (int k = 0; k < g->given; k++) if (!CARD[g->gift[k]].fx.stevie || stage_options(&g->seat[me])) pick(g, me, g->gift[k]);
    if (g->picks[me]) {
      g->asked = (uint8_t)(1 << me);
      CHOOSE(2, TAKE_LEADER);
      f->a = g->answer[me].card, f->b = 0;
      if (CARD[f->a].fx.stevie && stage_options(&g->seat[me]) > 1) {
        nobody(g), g->asked = (uint8_t)(1 << me);
        for (int k = 0; k < stage_options(&g->seat[me]); k++) pick(g, me, k);
        CHOOSE(3, PICK_STAGE);
        f->b = g->answer[me].card;
      }
      drop(g->gift, &g->given, f->a);
      g->answer[me] = (Move){BUILD, f->a, f->b, 0};
      resolve(g, 1 << me, 1);
      CALL(4, SETTLE);
    }
    EACH(j, g->givers) if (g->box) g->seat[j].leader[g->seat[j].leaders++] = g->leader_box[--g->box];
    memmove(g->leader_box + g->given, g->leader_box, g->box);
    memcpy(g->leader_box, g->gift, g->given);
    g->box = (uint8_t)(g->box + g->given), g->given = 0;
  }
  END
}

static int toll(Game *g, Frame *f) { /* the highest tax of the turn, and the pirates */
  BEGIN
  {
    int top = 0, pirates = 0;
    for (int i = 0; i < g->n; i++) top = g->tax[i] > top ? g->tax[i] : top, pirates += g->pirates[i];
    for (int i = 0; i < g->n; i++) {
      const Seat *p = city(g, i);
      if (p->fleet_power & 1) continue;
      int owed = top && g->tax[i] != top && top > level(p) ? top - level(p) : 0;
      owed += level(p) * (pirates - g->pirates[i]);
      if (owed) lose(g, i, owed);
    }
    memset(g->tax, 0, sizeof g->tax), memset(g->pirates, 0, sizeof g->pirates);
  }
  CALL(1, SETTLE);
  END
}

static int end_turn(Game *g, Frame *f) {
  BEGIN
  do {
    if (g->modules & ARMADA) CALL(1, FLEETS);
    CALL(2, POWERS);
  } while (waves(g) || g->explorers);
  for (int i = 0; i < g->n; i++)
    if (g->tax[i] || g->pirates[i]) {
      CALL(3, TOLL);
      break;
    }
  END
}

static int recruiting(Game *g, Frame *f) {
  BEGIN
  g->turn = 0, nobody(g);
  for (int i = 0; i < g->n; i++) if (g->seat[i].leaders) g->asked |= (uint8_t)(1 << i);
  if (g->asked) {
    ask(g, RECRUIT);
    STOP(1);
    resolve(g, g->asked, 0);
    CALL(2, SETTLE);
    CALL(3, END_TURN);
    raise_tower(g);
    if (g->age == 3)
      for (int i = 0; i < g->n; i++) if (!g->seat[i].board->fx.leader_off) g->seat[i].leaders = 0; /* Rome B keeps them */
  }
  g->mode = PLAY;
  END
}

static void penalty(Game *g, int i, int paid) {
  const Project *project = &PROJECT[g->project[g->age - 1]];
  Seat *p = &g->seat[i];
  if (project->color) remove_card(p, paid), g->discards[paid]++;
  else if (project->coins) p->coins = (int16_t)(p->coins - project->coins);
  else p->token[(paid / 10 + 1) / 2]--, p->token[(paid % 10 + 1) / 2]--;
}
static void fail_project(Game *g) {
  const Project *project = &PROJECT[g->project[g->age - 1]];
  nobody(g), g->penalty_cards = project->color != 0;
  for (int i = 0; i < g->n; i++) {
    Seat *p = &g->seat[i];
    if (p->pawns[g->age - 1]) continue;
    if (project->color) {
      for (int k = 0; k < p->cards; k++) if (CARD[p->card[k]].color == project->color - 1) pick(g, i, p->card[k]);
    } else if (project->coins) {
      if (p->coins >= project->coins) pick(g, i, project->coins);
    } else
      for (int a = 1; a < 4; a++)
        for (int b = a; b < 4; b++) if (p->token[a] && p->token[b] && (a != b || p->token[a] > 1)) pick(g, i, 10 * (2 * a - 1) + 2 * b - 1);
    if (g->picks[i] > 1) g->asked |= (uint8_t)(1 << i);
    else if (g->picks[i]) penalty(g, i, g->pick[i][0]);
    else p->edifice_debt = (int16_t)(p->edifice_debt + FAILED[g->age - 1]);
  }
}

static int play_age(Game *g, Frame *f) {
  BEGIN
  g->last_turn = g->hands - 2;
  for (int i = 0; i < g->n; i++) {
    g->seat[i].free_used = 0, g->seat[i].held = g->hands;
    memcpy(g->seat[i].hand, g->deck[g->age - 1] + i * g->hands, g->hands);
  }
  for (g->turn = 0; g->turn <= g->last_turn; g->turn++) {
    nobody(g), g->asked = EVERYONE, ask(g, PLAY);
    STOP(1);
    resolve(g, g->asked, 0);
    CALL(2, SETTLE);
    if (g->turn == g->last_turn) {
      nobody(g);
      for (int i = 0; i < g->n; i++) if (g->seat[i].held && city(g, i)->last) g->asked |= (uint8_t)(1 << i);
      if (g->asked) {
        ask(g, LAST_CARD);
        STOP(3);
        resolve(g, g->asked, 0);
        CALL(4, SETTLE);
      }
      for (int i = 0; i < g->n; i++) while (g->seat[i].held) g->discards[g->seat[i].hand[--g->seat[i].held]]++;
    }
    CALL(5, END_TURN);
    raise_tower(g);
    if (!g->frozen_hands) pass(g, g->age != 2);
    g->frozen_hands = 0;
  }
  g->turn = g->last_turn, g->mode = PLAY;
  if ((g->modules & EDIFICE) && !g->state[g->age - 1]) {
    g->state[g->age - 1] = 2;
    fail_project(g);
    if (g->asked) {
      ask(g, PENALTY);
      STOP(6);
      EACH(i, g->asked) penalty(g, i, g->answer[i].card);
    }
    g->mode = PLAY;
  }
  nobody(g), f->b = 1;
  for (int i = 0; i < g->n; i++) {
    if (g->seat[i].war_choice && city(g, i)->chooses_war) g->asked |= (uint8_t)(1 << i);
    g->seat[i].war_choice = 0;
  }
  if (g->asked) {
    CHOOSE(7, PICK_WAR);
    f->b = 2;
    EACH(i, g->asked) if (!g->answer[i].card) f->b = 0;
  }
  while (f->b) conflict(g), f->b--;
  for (int i = 0; i < g->n; i++) g->seat[i].boarded = 0;
  if (g->modules & ARMADA) {
    nobody(g), f->a = EVERYONE;
    for (int i = 0; i < g->n; i++) if (city(g, i)->fleet_power & 2) g->asked |= (uint8_t)(1 << i);
    if (g->asked) {
      CHOOSE(8, PICK_NAVAL);
      EACH(i, g->asked) if (g->answer[i].card) f->a &= (uint8_t)~(1 << i);
    }
    naval_conflict(g, f->a);
  }
  END
}

static int whole_game(Game *g, Frame *f) {
  BEGIN
  if (g->modules & LEADERS) {
    for (f->a = 0; f->a < 4; f->a++) {
      nobody(g), g->turn = f->a, g->asked = EVERYONE, ask(g, DRAFT);
      STOP(1);
      EACH(i, g->asked) drop(g->seat[i].hand, &g->seat[i].held, g->answer[i].card), g->seat[i].leader[g->seat[i].leaders++] = g->answer[i].card;
      pass(g, 0);
    }
  }
  if (g->modules & BABEL) {
    for (int i = 0; i < g->n; i++) memcpy(g->seat[i].hand, g->start_tile[i], 3), g->seat[i].held = 3;
    for (f->a = 0; f->a < 2; f->a++) {
      nobody(g), g->turn = f->a, g->asked = EVERYONE, ask(g, TILE);
      STOP(2);
      EACH(i, g->asked) drop(g->seat[i].hand, &g->seat[i].held, g->answer[i].card), g->seat[i].tile[g->seat[i].tiles++] = g->answer[i].card;
      pass(g, 0);
    }
    for (int i = 0; i < g->n; i++) g->seat[i].tile[g->seat[i].tiles++] = g->seat[i].hand[0], g->seat[i].held = 0;
  }
  for (g->age = 1; g->age <= 3; g->age++) {
    if (g->modules & LEADERS) CALL(3, RECRUITING);
    CALL(4, AGE);
  }
  g->age = 3, g->final = 1, g->asked = 0, g->ask = OVER;
  END
}

static void run(Game *g) {
  static int (*const ROUTINE[])(Game *, Frame *) = {whole_game, play_age, recruiting, settle, end_turn, fleets, powers, swap, toll};
  while (g->depth) {
    Frame *f = &g->frame[g->depth - 1];
    if (ROUTINE[f->routine](g, f)) return;
  }
}
void take_turn(Game *g, const Move *move) {
  EACH(i, g->asked) g->answer[i] = move[i];
  run(g);
}

/* ---- points ---- */
static int points_of(Game *g, int i, const Fx *f, int under) {
  const Seat *p = city(g, i);
  int sum = f->points;
  for (int k = 0; k < f->tallies; k++) {
    const Tally *t = &f->tally[k];
    if (!t->points) continue;
    const int v = t->points * tally(g, i, t);
    sum += t->limit && v > t->limit ? t->limit : v;
  }
  if (!f->special) return sum;
  if (f->set_points) {
    int least = 99;
    EACH(c, f->set_colors) if (p->color[c] < least) least = p->color[c];
    sum += f->set_points * least;
  }
  if (f->variety) for (int c = 0; c < WHITE; c++) sum += f->variety * (p->color[c] > 0);
  if (f->best_color) {
    int most = 0;
    for (int c = 0; c < WHITE; c++) if (p->color[c] > most) most = p->color[c];
    sum += most;
  }
  if (f->pawn_set && p->pawns[0] && p->pawns[1] && p->pawns[2]) sum += f->pawn_set;
  if (f->fewer) {
    const int v = f->fewer - p->token[1] - p->token[2] - p->token[3];
    sum += v > 0 ? v : 0;
  }
  if (f->under && g->final) sum += f->under * (city(g, L(i))->color[under] + city(g, R(i))->color[under]);
  return sum + f->tile_points * p->laid + f->level_points * level(p) + f->island_points * p->isles;
}

typedef struct { int n[3], wild; } Symbols;
static int symbol_points(const int *n, int wild, int set) {
  int best = 0;
  for (int t = 0; t <= wild; t++)
    for (int e = 0; e <= wild - t; e++) {
      const int a = n[0] + t, b = n[1] + e, c = n[2] + wild - t - e, low = a < b ? a : b, sum = a * a + b * b + c * c + set * (low < c ? low : c);
      if (sum > best) best = sum;
    }
  return best;
}
static int leads(const int *n, int k) { return n[k] >= n[0] && n[k] >= n[1] && n[k] >= n[2]; }

/* pool: the neighbors' symbols; copies: how many of them count here. */
static int copy_points(Symbols s, const int *pool, int copies, int set) {
  const int all = pool[0] + pool[1] + pool[2];
  if (copies > all) copies = all;
  if (!copies) return symbol_points(s.n, s.wild, set);
  int best = 0;
  for (int t = 0; t <= copies && t <= pool[0]; t++)
    for (int e = 0; e <= copies - t && e <= pool[1]; e++) {
      const int c = copies - t - e;
      if (c > pool[2]) continue;
      const int n[3] = {s.n[0] + t, s.n[1] + e, s.n[2] + c}, v = symbol_points(n, s.wild, set);
      if (v > best) best = v;
    }
  return best;
}
static int science(Game *g, int i, Symbols s, int majorities) {
  const Seat *p = city(g, i);
  int best = 0;
  if (majorities) {
    for (int k = 0; k < 3; k++)
      if (leads(s.n, k)) {
        Symbols more = s;
        more.n[k]++;
        const int v = science(g, i, more, majorities - 1);
        if (v > best) best = v;
      }
    return best;
  }
  int pool[3] = {0};
  if (p->copy_science)
    for (int side = 0; side < 2; side++) {
      const Seat *q = city(g, side ? R(i) : L(i));
      for (int k = 0; k < q->cards; k++) {
        const Card *c = &CARD[q->card[k]];
        if (c->color == GREEN && c->fx.science) pool[c->fx.science - 1]++;
      }
    }
  const int set = 7 + p->set_bonus, swaps = led_by(p, C_AGANICE), doubles = led_by(p, C_ENHEDUANNA) && (s.n[0] || s.n[1] || s.n[2] || s.wild || p->copy_science);
  for (int out = -1; out < (swaps ? 3 : 0); out++) {
    Symbols one = s;
    if (out >= 0) {
      if (!s.n[out]) continue;
      one.n[out]--, one.wild++;
    }
    for (int k = 0; k < (doubles ? 3 : 1); k++) {
      Symbols two = one;
      if (doubles) {
        if (!leads(one.n, k)) continue;
        two.n[k]++;
      }
      const int v = copy_points(two, pool, p->copy_science, set);
      if (v > best) best = v;
    }
  }
  return best;
}

static int guild_points(Game *g, int i, int c) {
  const Seat *p = city(g, i);
  int v = points_of(g, i, &CARD[c].fx, 0);
  if (c == C_DECORATORS_GUILD && p->stages == p->board->slots) v += 7;
  return (g->modules & ARMADA) && v > 10 ? 10 : v;
}
/* Copy the guilds that add the most points. */
static int best_guilds(Game *g, int i, const uint8_t *guild, int guilds, int copies, Symbols *s) {
  const int majority = city(g, i)->majority;
  int sum = 0, used = 0;
  while (copies--) {
    const int now = science(g, i, *s, majority);
    int best = -999, which = -1, points = 0;
    Symbols then = *s;
    for (int k = 0; k < guilds; k++) {
      if (used >> k & 1) continue;
      const Fx *f = &CARD[guild[k]].fx;
      Symbols more = *s;
      if (f->science) more.n[f->science - 1]++;
      more.wild += f->wild;
      const int v = guild_points(g, i, guild[k]), gains = v + (f->science || f->wild ? science(g, i, more, majority) - now : 0);
      if (gains > best) best = gains, which = k, points = v, then = more;
    }
    if (which < 0) break;
    used |= 1 << which, sum += points, *s = then;
  }
  return sum;
}

void score(Game *g, int i, int out[COLUMNS]) {
  enum { WAR, TREASURY, WONDERS, CIVILIAN, COMMERCE, GUILDS, SCIENCE, LEADER, CITY_, FLEET, SEA, ISLANDS, TOWER, EDIFICES, TOTAL };
  static const uint8_t COLUMN[COLORS] = {COMMERCE, COMMERCE, CIVILIAN, COMMERCE, COMMERCE, COMMERCE, GUILDS, CITY_, LEADER};
  const Seat *p = city(g, i);
  uint8_t guild[2 * CITY];
  int guilds = 0;
  memset(out, 0, COLUMNS * sizeof *out);
  out[WAR] = p->token[1] + 3 * p->token[2] + 5 * p->token[3] - p->token[0];
  out[TREASURY] = p->coins / 3 - p->debt;
  Symbols s = {{p->science[0], p->science[1], p->science[2]}, p->wild};
  if (p->copy_guild) {
    for (int side = 0; side < 2; side++) {
      const Seat *q = city(g, side ? R(i) : L(i));
      for (int k = 0; k < q->cards; k++) if (CARD[q->card[k]].color == PURPLE && !in(p->has, q->card[k])) guild[guilds++] = q->card[k];
    }
    out[GUILDS] += best_guilds(g, i, guild, guilds, p->copy_guild, &s);
  }
  for (int k = 0; k < p->stages; k++) out[WONDERS] += points_of(g, i, &p->form[p->stage_slot[k]][p->stage_form[k]]->fx, p->under[k]);
  for (int k = 0; k < p->cards; k++) {
    const Card *c = &CARD[p->card[k]];
    const int v = points_of(g, i, &c->fx, 0);
    out[COLUMN[c->color]] += c->color == PURPLE && (g->modules & ARMADA) && v > 10 ? 10 : v;
  }
  for (int k = 0; k < p->copies; k++) out[LEADER] += points_of(g, i, &CARD[p->copied[k]].fx, 0);
  for (int k = 0; k < p->buried; k++) out[WONDERS] += 2 * (CARD[p->buried_card[k]].coins ? CARD[p->buried_card[k]].coins : 3);
  if (in(p->has, C_DECORATORS_GUILD) && p->stages == p->board->slots) out[GUILDS] += 7;
  out[TOWER] = TOWER_POINTS[p->laid];
  if (g->modules & ARMADA) {
    out[FLEET] = FLEET_POINTS[p->fleet[2]], out[SEA] = p->naval_points;
    for (int k = 0; k < p->isles; k++) out[ISLANDS] += points_of(g, i, &ISLE[p->isle[k]].fx, 0);
  }
  for (int k = 0; k < p->rewards; k++) out[EDIFICES] += points_of(g, i, &PROJECT[p->reward[k]].fx, 0);
  out[EDIFICES] -= p->edifice_debt;
  if (p->repeat_guild) {
    guilds = 0;
    for (int k = 0; k < p->cards; k++) if (CARD[p->card[k]].color == PURPLE) guild[guilds++] = p->card[k];
    out[EDIFICES] += best_guilds(g, i, guild, guilds, p->repeat_guild, &s);
  }
  out[SCIENCE] = science(g, i, s, p->majority);
  if (p->color[WHITE] || p->copies) {
    static const struct { uint8_t card, color; } MOST[4] = {{C_CORNELIA, YELLOW}, {C_THEANO, GREEN}, {C_EURYPYLE, RED}, {C_PHRYNE, BLUE}};
    const Seat *l = city(g, L(i)), *r = city(g, R(i));
    if (led_by(p, C_GORGO)) out[LEADER] += p->token[1] / 2 + 3 * (p->token[2] / 2) + 5 * (p->token[3] / 2);
    if (led_by(p, C_AGRIPPINA) && p->color[WHITE] == in(p->has, C_AGRIPPINA)) out[LEADER] += 7;
    if (led_by(p, C_CYNISCA) && !p->token[0]) out[LEADER] += 6;
    for (int k = 0; k < 4; k++) {
      const int c = MOST[k].color;
      if (led_by(p, MOST[k].card) && p->color[c] > l->color[c] && p->color[c] > r->color[c]) out[LEADER] += 5;
    }
    if (led_by(p, C_MAKEDA) && p->coins > l->coins && p->coins > r->coins) out[LEADER] += 5;
  }
  for (int k = 0; k < TOTAL; k++) out[TOTAL] += out[k];
}

int final_place(Game *g, int seat) {
  int points[SEATS], coins[SEATS], place = 0;
  for (int i = 0; i < g->n; i++) {
    int out[COLUMNS];
    score(g, i, out);
    points[i] = out[COLUMNS - 1], coins[i] = g->seat[i].coins;
  }
  if (g->options & TEAMS)
    for (int i = 0; i < g->n; i += 2) points[i] = points[i + 1] = points[i] + points[i + 1], coins[i] = coins[i + 1] = coins[i] + coins[i + 1];
  for (int i = 0; i < g->n; i++) place += points[i] > points[seat] || (points[i] == points[seat] && coins[i] > coins[seat]);
  return g->options & TEAMS ? place / 2 : place;
}

/* ---- setting up ---- */
void start_game(Game *g, const Setup *s) {
  memset(g, 0, sizeof *g);
  g->n = s->n, g->modules = s->modules, g->options = s->options, g->rng = s->rng, g->hands = s->hands;
  memcpy(g->leader_box, s->leader_box, sizeof s->leader_box), g->box = s->box;
  memcpy(g->project, s->project, 3), memcpy(g->yard, s->yard, SEATS), memcpy(g->isles, s->isles, 3), memcpy(g->isle, s->isle, sizeof s->isle);
  memcpy(g->start_tile, s->tile, sizeof s->tile), memcpy(g->deck, s->deck, sizeof s->deck);
  if (s->modules & EDIFICE) memset(g->pawns, PAWNS[s->n], 3);
  for (int i = 0; i < s->n; i++) {
    Seat *p = &g->seat[i];
    p->board = &BOARD[s->wonder[i]][s->night[i]], p->wonder = s->wonder[i], p->night = s->night[i], p->stale = 1;
    p->coins = (int16_t)((s->modules & LEADERS ? 6 : 3) + p->board->extra);
    if (s->modules & LEADERS) memcpy(p->hand, s->leader[i], 4), p->held = 4;
  }
  for (int i = 0; i < s->n; i++) { /* the Manneken Pis copies stages of its neighbors */
    Seat *p = &g->seat[i];
    for (int k = 0; k < p->board->slots; k++) {
      const uint8_t *copy = p->board->copy[k];
      const Board *from = copy[0] ? g->seat[copy[0] == 1 ? L(i) : R(i)].board : p->board;
      const int one = copy[0] ? (copy[1] ? copy[1] : from->slots) - 1 : k;
      if (copy[0] && from->any_order) {
        for (int at = 0; at < from->slots; at++) for (int o = 0; o < from->forms[at]; o++) p->form[k][p->forms[k]++] = &from->stage[at][o];
      } else if (one < from->slots)
        for (int o = 0; o < from->forms[one]; o++) p->form[k][p->forms[k]++] = &from->stage[one][o];
    }
  }
  g->depth = 1, g->frame[0] = (Frame){.routine = GAME};
  run(g);
}

static void sample(uint64_t *rng, uint8_t *to, int *size, uint8_t *pool, int count, int want) {
  shuffle(rng, pool, count);
  for (int k = 0; k < count && k < want; k++) to[(*size)++] = pool[k];
}

/* The mix that networks train on and the site's leaderboard plays: a fifth base games, a third with every expansion, the rest at random.
   draw_expansions in seven_wonders/arena.py is the same. */
int mix_modules(uint64_t *rng) {
  const int kind = (int)(draw(rng) % 15);
  return kind < 3 ? 0 : kind < 8 ? 127 : (int)(draw(rng) & 127);
}

void shuffle_setup(Setup *s, int n, int modules, int options, uint64_t seed) {
  uint64_t rng = seed;
  uint8_t pool[256];
  int count = 0;
  memset(s, 0, sizeof *s);
  s->n = (uint8_t)n, s->modules = (uint8_t)modules, s->options = (uint8_t)options;
  for (int k = 0; k < BOARDS; k++) if (!(BOARD[k][0].need & ~modules)) pool[count++] = (uint8_t)k;
  shuffle(&rng, pool, count);
  memcpy(s->wonder, pool, (size_t)n);
  for (int i = 0; i < n; i++) s->night[i] = (uint8_t)below(&rng, 2);
  if (modules & LEADERS) {
    count = 0;
    for (int c = 0; c < CARDS; c++)
      if (CARD[c].color == WHITE && !(CARD[c].need & ~modules) && (!CARD[c].expert || options & EXPERT) && (!CARD[c].bonus || options & BONUS)) pool[count++] = (uint8_t)c;
    shuffle(&rng, pool, count);
    for (int i = 0; i < n; i++) for (int k = 0; k < 4; k++) s->leader[i][k] = pool[--count];
    memcpy(s->leader_box, pool, (size_t)count), s->box = (uint8_t)count;
  }
  if (modules & EDIFICE)
    for (int a = 0; a < 3; a++) {
      count = 0;
      for (int k = 0; k < PROJECTS; k++) if (PROJECT[k].age == a + 1) pool[count++] = (uint8_t)k;
      s->project[a] = pool[below(&rng, count)];
    }
  if (modules & ARMADA) {
    for (int k = 0; k < 7; k++) pool[k] = (uint8_t)k;
    shuffle(&rng, pool, 7);
    memcpy(s->yard, pool, (size_t)n);
    for (int k = 0; k < ISLES; k++) s->isle[ISLE[k].level - 1][s->isles[ISLE[k].level - 1]++] = (uint8_t)k;
    for (int a = 0; a < 3; a++) shuffle(&rng, s->isle[a], s->isles[a]);
  }
  if (modules & BABEL) {
    for (int k = 0; k < 24; k++) pool[k] = (uint8_t)(k + 1);
    shuffle(&rng, pool, 24);
    memcpy(s->tile, pool, (size_t)(3 * n));
  }
  for (int age = 1; age <= 3; age++) {
    uint8_t deck[256];
    int size = 0;
    for (int k = 0; k < DEALS; k++)
      if (DEAL[k][0] == age && DEAL[k][2] <= n && !(CARD[DEAL[k][1]].need & ~modules) && !(CARD[DEAL[k][1]].need & ARMADA)) deck[size++] = DEAL[k][1];
    for (int kind = 0; kind < 3; kind++) { /* guilds, Armada cards, Cities cards */
      count = 0;
      if (kind == 1) {
        for (int k = 0; k < DEALS; k++) if (DEAL[k][0] == age && DEAL[k][2] <= n && !(CARD[DEAL[k][1]].need & ~modules) && CARD[DEAL[k][1]].need & ARMADA) pool[count++] = DEAL[k][1];
      } else
        for (int c = 0; c < CARDS; c++) if (CARD[c].age == age && !(CARD[c].need & ~modules) && (kind ? CARD[c].color == BLACK : CARD[c].guild)) pool[count++] = (uint8_t)c;
      sample(&rng, deck, &size, pool, count, kind ? n : n + 2);
    }
    shuffle(&rng, deck, size);
    s->hands = (uint8_t)(size / n);
    memcpy(s->deck[age - 1], deck, (size_t)(n * s->hands));
  }
  s->rng = rng;
}

/* First place is worth 1 and last place -1, plus a little for every point of lead. Partners share both. */
void results(Game *g, float *out) {
  int points[SEATS], all = 0, place[SEATS];
  const int team = g->options & TEAMS ? 2 : 1;
  for (int i = 0; i < g->n; i++) {
    int column[COLUMNS];
    score(g, i, column), points[i] = column[COLUMNS - 1], all += points[i], place[i] = final_place(g, i);
  }
  for (int i = 0; i < g->n; i++) {
    const int mine = points[i] + (team == 2 ? points[i ^ 1] : 0);
    out[i] = 1 - 2 * (float)place[i] / (float)(g->n / team - 1) + 0.02f * ((float)mine / (float)team - (float)(all - mine) / (float)(g->n - team));
  }
}

/* Another game that looks the same to this seat. A card counts as seen when it is in its hand or in a city. It does not
   remember hands that it passed on, so it knows a little less than a good player. */
void imagine(Game *g, int seat, uint64_t seed) {
  Setup s;
  uint8_t pool[256];
  int count = 0, dealt = 0, top;
  shuffle_setup(&s, g->n, g->modules, g->options, seed);
  g->rng = draw(&seed);
  for (int k = 0; k < g->depth; k++) dealt |= g->frame[k].routine == AGE;
  for (int a = dealt ? g->age : g->age ? g->age - 1 : 0; a < 3; a++) memcpy(g->deck[a], s.deck[a], sizeof s.deck[a]);
  if (dealt && g->ask != FROM_DISCARDS) {
    /* This Age: whatever is not in sight goes back to the other hands, the discards and under the Wonders. */
    int seen[CARDS] = {0}, spare = 0, thrown = 0;
    uint8_t rare[CARDS];
    for (int k = 0; k < g->seat[seat].held; k++) seen[g->seat[seat].hand[k]]++;
    for (int i = 0; i < g->n; i++) for (int k = 0; k < g->seat[i].cards; k++) seen[g->seat[i].card[k]]++;
    for (int c = 0; c < CARDS; c++) /* nobody knows which guilds and Cities cards were left out */
      if (CARD[c].age == g->age && !(CARD[c].need & ~g->modules) && (CARD[c].guild || CARD[c].color == BLACK) && !seen[c]) rare[spare++] = (uint8_t)c;
    shuffle(&seed, rare, spare);
    for (int k = 0; k < g->n * g->hands; k++) {
      const uint8_t c = g->deck[g->age - 1][k];
      if (seen[c]) seen[c]--;
      else pool[count++] = (CARD[c].guild || CARD[c].color == BLACK) && spare ? rare[--spare] : c;
    }
    shuffle(&seed, pool, count);
    for (int i = 0; i < g->n; i++) for (int k = 0; i != seat && k < g->seat[i].held && count; k++) g->seat[i].hand[k] = pool[--count];
    for (int c = 0; c < CARDS; c++) if (CARD[c].age == g->age) thrown += g->discards[c], g->discards[c] = 0;
    while (thrown-- && count) g->discards[pool[--count]]++;
  } else if (!dealt) { /* Leaders or tiles still go around */
    for (int i = 0; i < g->n; i++) for (int k = 0; i != seat && k < g->seat[i].held; k++) pool[count++] = g->seat[i].hand[k];
    shuffle(&seed, pool, count);
    for (int i = 0; i < g->n; i++) for (int k = 0; i != seat && k < g->seat[i].held; k++) g->seat[i].hand[k] = pool[--count];
  }
  count = 0;
  if (g->ask != GIVE_LEADER && g->ask != TAKE_LEADER) {
    for (int i = 0; i < g->n; i++) for (int k = 0; i != seat && k < g->seat[i].leaders; k++) pool[count++] = g->seat[i].leader[k];
    top = count;
    for (int k = 0; k < g->box; k++) pool[top++] = g->leader_box[k];
    shuffle(&seed, pool, top), count = top;
    for (int i = 0; i < g->n; i++) for (int k = 0; i != seat && k < g->seat[i].leaders; k++) g->seat[i].leader[k] = pool[--count];
    memcpy(g->leader_box, pool, g->box);
  }
  for (int a = 0; a < 3; a++) shuffle(&seed, g->isle[a], g->isles[a]);
}
