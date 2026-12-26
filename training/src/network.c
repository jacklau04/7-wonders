#include "network.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(__APPLE__)
#define ACCELERATE_NEW_LAPACK
#include <Accelerate/Accelerate.h>
#elif defined(BLAS)
#include <cblas.h>
/* The trainer has threads of its own, and more of them inside each product only get in the way. */
void openblas_set_num_threads(int) __attribute__((weak));
__attribute__((constructor)) static void one_thread(void) { if (openblas_set_num_threads) openblas_set_num_threads(1); }
#endif

/* c += a * b, with a or b turned on its side when asked */
static void product(int ta, int tb, int m, int n, int k, const float *a, int lda, const float *b, int ldb, float *c, int ldc) {
#if defined(__APPLE__) || defined(BLAS)
  cblas_sgemm(CblasRowMajor, ta ? CblasTrans : CblasNoTrans, tb ? CblasTrans : CblasNoTrans, m, n, k, 1, a, lda, b, ldb, 1, c, ldc);
#else
  for (int p = 0; ta && p < k; p++) /* the only uses are plain, a turned or b turned */
    for (int i = 0; i < m; i++) {
      const float v = a[p * lda + i];
      if (v != 0) for (int j = 0; j < n; j++) c[i * ldc + j] += v * b[p * ldb + j];
    }
  for (int i = 0; !ta && i < m; i++) {
    for (int p = 0; !tb && p < k; p++) {
      const float v = a[i * lda + p];
      if (v != 0) for (int j = 0; j < n; j++) c[i * ldc + j] += v * b[p * ldb + j];
    }
    for (int j = 0; tb && j < n; j++) {
      float sum = 0;
      for (int p = 0; p < k; p++) sum += a[i * lda + p] * b[j * ldb + p];
      c[i * ldc + j] += sum;
    }
  }
#endif
}

static void lay_out(Net *net) {
  int h = net->hidden;
  float *at = net->all;
  net->w1 = at, at += INPUTS * h, net->b1 = at, at += h;
  net->w2 = at, at += h * h, net->b2 = at, at += h;
  net->wp = at, at += PARTS * h, net->bp = at, at += PARTS;
  net->wv = at, at += h, net->bv = at, at += 1;
}

static float gauss(uint64_t *rng) {
  float u = (float)((draw(rng) >> 40) + 1) / 16777217.f, v = (float)(draw(rng) >> 40) / 16777216.f;
  return sqrtf(-2 * logf(u)) * cosf(6.2831853f * v);
}

Net net_new(int hidden, uint64_t seed) {
  Net net = {.hidden = hidden, .size = INPUTS * hidden + hidden * hidden + hidden * PARTS + PARTS + 3 * hidden + 1};
  net.all = calloc((size_t)net.size, sizeof(float));
  lay_out(&net);
  if (!seed) return net;
  for (int i = 0; i < INPUTS * hidden; i++) net.w1[i] = gauss(&seed) * sqrtf(2.f / 100); /* about 100 inputs are in use */
  for (int i = 0; i < hidden * hidden; i++) net.w2[i] = gauss(&seed) * sqrtf(2.f / (float)hidden);
  for (int i = 0; i < hidden * PARTS; i++) net.wp[i] = gauss(&seed) * 0.01f / sqrtf((float)hidden);
  for (int i = 0; i < hidden; i++) net.wv[i] = gauss(&seed) * 0.5f / sqrtf((float)hidden);
  return net;
}
void net_copy(Net *to, const Net *from) { memcpy(to->all, from->all, (size_t)from->size * sizeof(float)); }
void net_free(Net *net) { free(net->all), net->all = NULL; }

int net_save(const Net *net, const char *path) {
  char part[1024];
  snprintf(part, sizeof part, "%s.part", path);
  FILE *f = fopen(part, "wb");
  if (!f) return 0;
  const int32_t head[4] = {0x57374e33, INPUTS, net->hidden, PARTS};
  int ok = fwrite(head, sizeof head, 1, f) == 1 && fwrite(net->all, sizeof(float), (size_t)net->size, f) == (size_t)net->size;
  return !fclose(f) && ok && !rename(part, path);
}
int net_load(Net *net, const char *path) {
  int32_t head[4];
  FILE *f = fopen(path, "rb");
  if (!f) return 0;
  int ok = fread(head, sizeof head, 1, f) == 1 && head[0] == 0x57374e33 && head[1] == (int)INPUTS && head[3] == (int)PARTS && head[2] > 0 && head[2] <= 4096;
  if (ok) *net = net_new(head[2], 0), ok = fread(net->all, sizeof(float), (size_t)net->size, f) == (size_t)net->size;
  fclose(f);
  return ok;
}

static void add(float *restrict to, const float *restrict from, float times, int n) { for (int i = 0; i < n; i++) to[i] += times * from[i]; }
/* to += rows[at[0]] * times[0] + rows[at[1]] * times[1] + ..., four at a time, which saves reading and writing to */
static void add_rows(float *restrict to, const float *restrict rows, const uint16_t *at, const float *times, int count, int n) {
  int k = 0;
  for (; k + 4 <= count; k += 4) {
    const float *a = rows + at[k] * n, *b = rows + at[k + 1] * n, *c = rows + at[k + 2] * n, *d = rows + at[k + 3] * n;
    const float ta = times[k], tb = times[k + 1], tc = times[k + 2], td = times[k + 3];
    for (int i = 0; i < n; i++) to[i] += ta * a[i] + tb * b[i] + tc * c[i] + td * d[i];
  }
  for (; k < count; k++) add(to, rows + at[k] * n, times[k], n);
}
static float dot(const float *a, const float *b, int n) {
  float sum = 0;
  for (int i = 0; i < n; i++) sum += a[i] * b[i];
  return sum;
}
static void relu(float *x, int n) { for (int i = 0; i < n; i++) x[i] = x[i] > 0 ? x[i] : 0; }

int distinct_parts(const Parts *option, int count, uint16_t *part) {
  uint8_t seen[PARTS] = {0};
  int n = 0;
  seen[NO_PART] = 1;
  for (int k = 0; k < count; k++)
    for (int q = 0; q < PIECES; q++) if (!seen[option[k][q]]) seen[option[k][q]] = 1, part[n++] = option[k][q];
  return n;
}

void net_run(const Net *net, const Row *row, int rows, float *h, float *out, float *value) {
  const int n = net->hidden;
  float *h1 = h, *h2 = h + rows * n;
  for (int i = 0; i < rows; i++) {
    memcpy(h1 + i * n, net->b1, (size_t)n * sizeof(float)), memcpy(h2 + i * n, net->b2, (size_t)n * sizeof(float));
    add_rows(h1 + i * n, net->w1, row[i].at, row[i].is, row[i].inputs, n);
  }
  relu(h1, rows * n);
  product(0, 0, rows, n, n, h1, n, net->w2, n, h2, n), relu(h2, rows * n);
  for (int i = 0; i < rows; i++) {
    float *mine = out + i * PARTS;
    mine[NO_PART] = 0;
    for (int k = 0; k < row[i].parts; k++) mine[row[i].part[k]] = net->bp[row[i].part[k]] + dot(h2 + i * n, net->wp + row[i].part[k] * n, n);
    value[i] = net->bv[0] + dot(h2 + i * n, net->wv, n);
  }
}

void net_learn(const Net *net, const Row *row, int rows, const float *h, const float *dp, const float *dv, float *work, Net *grad) {
  const int n = net->hidden;
  const float *h1 = h, *h2 = h + rows * n;
  float *d1 = work, *d2 = work + rows * n;
  memset(work, 0, (size_t)(2 * rows * n) * sizeof(float));
  for (int i = 0; i < rows; i++) {
    float *down = d2 + i * n;
    for (int k = 0; k < row[i].parts; k++) {
      const int part = row[i].part[k];
      const float d = dp[i * PARTS + part];
      add(down, net->wp + part * n, d, n), add(grad->wp + part * n, h2 + i * n, d, n), grad->bp[part] += d;
    }
    add(down, net->wv, dv[i], n), add(grad->wv, h2 + i * n, dv[i], n), grad->bv[0] += dv[i];
    for (int k = 0; k < n; k++) down[k] = h2[i * n + k] > 0 ? down[k] : 0;
    add(grad->b2, down, 1, n);
  }
  product(1, 0, n, n, rows, h1, n, d2, n, grad->w2, n);
  product(0, 1, rows, n, n, d2, n, net->w2, n, d1, n);
  for (int i = 0; i < rows; i++) {
    float *down = d1 + i * n;
    for (int k = 0; k < n; k++) down[k] = h1[i * n + k] > 0 ? down[k] : 0;
    for (int k = 0; k < row[i].inputs; k++) add(grad->w1 + row[i].at[k] * n, down, row[i].is[k], n);
    add(grad->b1, down, 1, n);
  }
}

/* ---- what a seat sees. expert.py reads the online game in exactly this order. ---- */
static float most(float v, float top) { return v < top ? v : top; }

static float *near_seat(Game *g, int i, int total, float *x) {
  const Seat *p = seat_at(g, i);
  float *end = x + NEAR;
  int make[7] = {0}, sell[7] = {0};
  for (int k = 0; k < p->own; k++) for (int m = p->own_slot[k]; m; m &= m - 1) make[__builtin_ctz(m)] += p->own_many[k];
  for (int k = 0; k < p->sells; k++) for (int m = p->sell_slot[k]; m; m &= m - 1) sell[__builtin_ctz(m)] += p->sell_many[k];
  *x++ = (float)total / 30, *x++ = most(p->coins, 60) / 10, *x++ = (float)p->shields / 5;
  *x++ = (float)(p->token[1] + 3 * p->token[2] + 5 * p->token[3]) / 10, *x++ = (float)p->token[0] / 3;
  for (int k = 0; k < 3; k++) *x++ = (float)p->science[k] / 3;
  *x++ = p->wild, *x++ = (float)p->stages / 3, *x++ = (float)(p->board->slots - p->stages) / 3;
  for (int k = 0; k < COLORS; k++) *x++ = (float)p->color[k] / 4;
  for (int k = 0; k < 7; k++) *x++ = most((float)make[k], 6) / 2;
  for (int k = 0; k < 7; k++) *x++ = most((float)sell[k], 6) / 2;
  x[2 * p->wonder + p->night] = 1, x += 2 * BOARDS;
  for (int k = 0; k < 3; k++) *x++ = p->olympia >> k & 1;
  *x++ = p->last, *x++ = p->free_builds > p->free_used;
  *x++ = (float)p->debt / 5, *x++ = p->diplomacy, *x++ = (float)naval_strength(g, i) / 5;
  for (int k = 0; k < 4; k++) *x++ = (float)p->fleet[k] / 6;
  *x++ = (float)p->isles / 3, *x++ = (float)p->laid / 3, *x++ = (float)p->tiles / 3, *x++ = g->ask == DRAFT ? 0 : (float)p->leaders / 4; /* online, a kept Leader shows after the draft */
  for (int k = 0; k < 3; k++) *x++ = p->pawns[k];
  *x++ = (float)p->naval_points / 10;
  return end;
}

void look(Game *g, int seat, const int *total, const Move *move, const Price *price, int count, float *x) {
  const int n = g->n;
  memset(x, 0, INPUTS * sizeof *x);
  x = near_seat(g, seat, total[seat], x), x = near_seat(g, (seat + 1) % n, total[(seat + 1) % n], x), x = near_seat(g, (seat + n - 1) % n, total[(seat + n - 1) % n], x);
  for (int k = 0; k < 4; k++, x += FAR) { /* the rest of the table, going left */
    if (k + 2 > n - 2) continue;
    const int i = (seat + 2 + k) % n;
    const Seat *p = seat_at(g, i);
    x[0] = 1, x[1] = (float)total[i] / 30, x[2] = most(p->coins, 60) / 10, x[3] = (float)p->shields / 5, x[4] = (float)p->stages / 3;
    x[5] = (float)(p->science[0] + p->science[1] + p->science[2]) / 6, x[6] = (float)naval_strength(g, i) / 5, x[7] = (float)p->fleet[1] / 6;
    x[8] = (g->options & TEAMS) && i == (seat ^ 1);
  }
  const Seat *me = seat_at(g, seat);
  float *own = x, *hand = own + CARDS, *can = hand + CARDS, *cost = can + CARDS, *stage = cost + CARDS;
  for (int k = 0; k < me->cards; k++) own[me->card[k]] = 1;
  for (int k = 0; g->ask != DRAFT && k < me->leaders; k++) hand[me->leader[k]] = 0.5f; /* Leaders for later */
  for (int k = 0; k < count; k++) {
    const int kind = move[k].kind, c = move[k].card, o = move[k].option;
    if (kind >= SKIP || move[k].flags) continue;
    hand[c] = 1;
    if (kind == BUILD || kind == FREE) {
      const float v = (float)price[k].cost / 5;
      if (kind == BUILD && (!can[c] || v < cost[c])) cost[c] = v;
      can[c] = 1;
    }
    if (kind == STAGE && o < STAGES_SEEN) stage[2 * o] = 1, stage[2 * o + 1] = (float)price[k].cost / 5;
  }
  x = stage + 2 * STAGES_SEEN;
  x[g->ask] = 1, x += 19;
  if (g->age) x[g->age - 1] = 1;
  x += 3, x[g->turn] = 1, x += 8, x[n - 3] = 1, x += 5;
  for (int k = 0; k < 7; k++) *x++ = g->modules >> k & 1;
  *x++ = (g->options & TEAMS) != 0, *x++ = (g->options & TEAMS) && !(seat & 1), *x++ = g->ask == LOSS ? (float)me->loss / 10 : 0; /* the partner is to the left or right */
  for (int k = 0; k < 25; k++) *x++ = g->tiles >> k & 1;
  for (int k = 0; k < me->tiles; k++) x[me->tile[k]] = 1;
  x += 25;
  for (int k = 0; k < me->isles; k++) x[me->isle[k]] = 1;
  x += ISLAND_CARDS;
  float *state = x + PROJECT_CARDS;
  if (g->modules & EDIFICE)
    for (int a = 0; a < 3; a++) x[g->project[a]] = 1, state[a * 4 + g->state[a]] = 1, state[a * 4 + 3] = (float)g->pawns[a] / 5;
  x = state + 12;
  if (g->modules & ARMADA && g->ask != DRAFT) x[g->yard[seat]] = 1;
  x += 7;
  *x = me->joined >> g->age & 1;
}

void parts_of(const Game *g, int seat, const Move *move, const Price *price, int count, Parts *out) {
  for (int k = 0; k < count; k++) {
    const Move m = move[k];
    uint16_t *to = out[k];
    int used = 0;
    to[used++] = (uint16_t)(ACTION + m.kind * 8 + m.flags);
#define PART(where, what) to[used++] = (uint16_t)((where) + (what))
    if (m.kind == PICK) switch (g->ask) {
      case DRAFT: case COPY_LEADER: case TAKE_LEADER: PART(TAKE, m.card); break;
      case TILE: PART(TILE_KEPT, m.card); break;
      case LOSS: PART(LOSES, m.card < 15 ? m.card : 15); break;
      case RETURN_TOKEN: PART(TOKENS, m.card / 2); break;
      case PICK_FLEET: PART(FREE_FLEET, m.card); break;
      case PICK_ISLAND: PART(ISLAND, m.card); break;
      case PICK_WAR: PART(WAR, m.card); break;
      case PICK_NAVAL: PART(NAVAL_WAR, m.card); break;
      case PICK_STAGE: PART(CHOICE, m.card); break;
      default: /* BURY_LEADER, GIVE_LEADER and PENALTY, which can also ask for two tokens */
        if (g->ask == PENALTY && !g->penalty_cards) PART(TOKENS, 4 + (m.card / 10 / 2) * 3 + m.card % 10 / 2);
        else PART(GIVE, m.card);
    } else if (m.kind != SKIP) {
      PART(m.kind <= FREE ? TAKE : GIVE, m.card);
      if (m.kind == LAY) PART(TILE_LAID, m.option);
      else PART(COST, price[k].cost < 15 ? price[k].cost : 15);
      if (m.kind == STAGE) PART(CHOICE, m.option);
      if (price[k].left || price[k].right) PART(PAYS, (price[k].left > 0) + 2 * (price[k].right > 0));
      if (m.flags & SAIL && m.kind != STAGE) PART(SAILS, sailing(g, seat, m));
    }
#undef PART
    while (used < PIECES) to[used++] = NO_PART;
  }
}
