/* Learns the game with every expansion by playing itself: proximal policy optimization (PPO), all in C. */
#include <math.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "network.h"

enum { TABLES = 48, LONGEST = 72, SEEN = 400, PAST = 12, THREADS = 32 };
enum { SAMPLES = TABLES * 5 * 48, CHOICES = 24 * SAMPLES }; /* room for one round, which a long one may fill early */

/* A decision, with only the inputs that are not 0 and the parts of each legal move. */
typedef struct { uint32_t first; uint16_t options, pick, inputs, at[SEEN]; float is[SEEN], chance, value, gain, goal; } Sample;
static Row row_of(const Sample *s, const Parts *option, uint16_t *part) {
  return (Row){s->is, s->at, part, s->inputs, distinct_parts(option, s->options, part)};
}
typedef struct { int seat, table, first, count; } Turn;
typedef struct {
  const Net *net, *old;
  uint64_t rng;
  int modules, samples, choices, games, old_places, old_seats, vs_places, vs_seats;
  Sample *sample;
  Parts *choice;
  void *buffer[16];
  int buffers;
} Worker;

static volatile sig_atomic_t stop;
static void on_signal(int s) { (void)s, stop = 1; }
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec;
}
static float uniform(uint64_t *rng) { return (float)(draw(rng) >> 40) / 16777216.f; }

/* Turns the scores of the legal moves into chances. */
static void chances(const float *parts, const Parts *option, int n, float *p) {
  float top = -1e30f, sum = 0;
  for (int k = 0; k < n; k++) p[k] = move_score(parts, option[k]), top = p[k] > top ? p[k] : top;
  for (int k = 0; k < n; k++) sum += p[k] = expf(p[k] - top);
  for (int k = 0; k < n; k++) p[k] /= sum;
}
static int choose(const float *p, int n, uint64_t *rng) {
  float u = uniform(rng);
  int k = 0;
  while (k < n - 1 && (u -= p[k]) >= 0) k++;
  return k;
}

/* First place is worth 1 and last place -1, plus a little for every point of lead. Partners share both. */
static void results(Game *g, float *out) {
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

/* A fifth of the tables play the base game, a third play every expansion, the rest a random mix. */
static void set_table(Game *g, int allowed, uint64_t *rng) {
  Setup s;
  const int n = 3 + (int)(draw(rng) % 5);
  const float kind = uniform(rng);
  const int modules = allowed & (kind < 0.2f ? 0 : kind < 0.53f ? 127 : (int)(draw(rng) & 127));
  int options = (draw(rng) & 1 ? EXPERT : 0) | (draw(rng) % 4 ? BONUS : 0);
  if (modules & ARMADA && !(n & 1) && draw(rng) % 4 == 0) options |= TEAMS;
  shuffle_setup(&s, n, modules, options, draw(rng));
  start_game(g, &s);
}

/* A worker's buffers, allocated once and used again every round. */
static void *buffer(Worker *w, size_t size) {
  void **place = &w->buffer[w->buffers++];
  if (!*place) *place = calloc(1, size);
  if (!*place) fputs("out of memory\n", stderr), exit(1);
  return *place;
}

static void *self_play(void *arg) {
  Worker *w = arg;
  const int most = TABLES * SEATS, hidden = w->net->hidden;
  w->buffers = 0;
  Game *game = buffer(w, TABLES * sizeof *game);
  float x[INPUTS];
  float *h = buffer(w, sizeof(float) * (size_t)(2 * most * hidden)), *parts = buffer(w, sizeof(float) * (size_t)(most * PARTS));
  float *value = buffer(w, sizeof(float) * (size_t)most);
  uint16_t *part = buffer(w, sizeof(uint16_t) * (size_t)(2 * most * PARTS));
  Parts *option = buffer(w, sizeof(Parts) * (size_t)most * 128);
  Move *legal = buffer(w, sizeof(Move) * (size_t)most * 128);
  Turn *turn[2];
  Sample *seen[2];
  Row *row[2];
  for (int k = 0; k < 2; k++) {
    seen[k] = buffer(w, sizeof(Sample) * (size_t)most);
    row[k] = buffer(w, sizeof(Row) * (size_t)most);
    turn[k] = buffer(w, sizeof(Turn) * (size_t)most);
  }
  int(*history)[SEATS][LONGEST] = buffer(w, sizeof(int) * TABLES * SEATS * LONGEST), length[TABLES][SEATS] = {{0}};
  Move(*move)[SEATS] = buffer(w, TABLES * sizeof *move);
  uint8_t learner[TABLES];
  w->samples = w->choices = w->games = w->old_places = w->old_seats = w->vs_places = w->vs_seats = 0;
  for (int t = 0; t < TABLES; t++) {
    set_table(&game[t], w->modules, &w->rng);
    learner[t] = 127; /* at a quarter of the tables, some seats play as an earlier self */
    if (w->old && t % 4 == 0) learner[t] = (uint8_t)(1 << draw(&w->rng) % game[t].n | (draw(&w->rng) & 127));
    if (game[t].options & TEAMS) learner[t] = (uint8_t)((learner[t] & 21 ? learner[t] & 21 : 1) * 3); /* partners play alike */
  }
  for (int live = 1; live && !stop;) {
    static __thread Move all[MOVES];
    static __thread Price price[MOVES];
    int rows[2] = {0, 0}, used = 0;
    live = 0;
    for (int t = 0; t < TABLES; t++) {
      Game *g = &game[t];
      int total[SEATS];
      for (int i = 0; g->asked && i < g->n; i++) {
        int column[COLUMNS];
        score(g, i, column), total[i] = column[COLUMNS - 1];
      }
      for (int m = g->asked; m; m &= m - 1) {
        const int i = __builtin_ctz(m), count = moves(g, i, all, price);
        live = 1;
        if (count == 1) { /* nothing to decide */
          move[t][i] = all[0];
          continue;
        }
        const int who = !(learner[t] >> i & 1), at = rows[who]++, few = used + count > most * 128 ? most * 128 - used : count;
        look(g, i, total, all, price, few, x), parts_of(g, i, all, price, few, option + used);
        memcpy(legal + used, all, (size_t)few * sizeof *all);
        Sample *s = &seen[who][at];
        s->inputs = 0, s->options = (uint16_t)few;
        for (int k = 0; k < INPUTS && s->inputs < SEEN; k++) if (x[k] != 0) s->at[s->inputs] = (uint16_t)k, s->is[s->inputs++] = x[k];
        row[who][at] = row_of(s, option + used, part + (who * most + at) * PARTS);
        turn[who][at] = (Turn){i, t, used, few}, used += few;
      }
    }
    for (int who = 0; who < 2; who++) {
      if (!rows[who]) continue;
      net_run(who ? w->old : w->net, row[who], rows[who], h, parts, value);
      for (int r = 0; r < rows[who]; r++) {
        const Turn *now_ = &turn[who][r];
        const Parts *mine = option + now_->first;
        static __thread float p[MOVES];
        chances(parts + r * PARTS, mine, now_->count, p);
        const int pick = choose(p, now_->count, &w->rng), t = now_->table, i = now_->seat;
        move[t][i] = legal[now_->first + pick];
        if (who || w->samples == SAMPLES || length[t][i] == LONGEST || w->choices + now_->count > CHOICES) continue;
        Sample *s = &w->sample[w->samples];
        *s = seen[who][r];
        s->first = (uint32_t)w->choices, s->pick = (uint16_t)pick;
        s->chance = logf(p[pick] + 1e-9f), s->value = value[r];
        memcpy(w->choice + w->choices, mine, (size_t)now_->count * sizeof *mine), w->choices += now_->count;
        history[t][i][length[t][i]++] = w->samples++;
      }
    }
    for (int t = 0; t < TABLES; t++) if (game[t].asked) take_turn(&game[t], move[t]);
  }
  for (int t = 0; t < TABLES && !stop; t++, w->games++) {
    float out[SEATS];
    results(&game[t], out);
    for (int i = 0; i < game[t].n; i++) {
      float gain = 0, after = out[i];
      for (int k = length[t][i] - 1; k >= 0; k--) { /* how much better than expected each move turned out */
        Sample *s = &w->sample[history[t][i][k]];
        gain = after - s->value + 0.97f * gain;
        s->gain = gain, s->goal = gain + s->value, after = s->value;
      }
      if (w->old && t % 4 == 0) {
        const int place = 100 * final_place(&game[t], i) / (game[t].n / (game[t].options & TEAMS ? 2 : 1) - 1);
        if (learner[t] >> i & 1) w->vs_places += place, w->vs_seats++;
        else w->old_places += place, w->old_seats++;
      }
    }
  }
  return NULL;
}

typedef struct {
  const Net *net;
  Net grad;
  Worker *from;
  const int *pick; /* which samples: worker * SAMPLES + place */
  int rows, batch;
  float entropy, clip, mean, spread, loss[3];
  Row *row;
  uint16_t *part;
  float *h, *work, *parts, *value, *dp, *dv;
} Lesson;

static void *study(void *arg) {
  Lesson *l = arg;
  memset(l->grad.all, 0, (size_t)l->grad.size * sizeof(float));
  memset(l->loss, 0, sizeof l->loss);
  if (!l->rows) return NULL;
  for (int r = 0; r < l->rows; r++) {
    const Worker *from = &l->from[l->pick[r] / SAMPLES];
    const Sample *s = &from->sample[l->pick[r] % SAMPLES];
    l->row[r] = row_of(s, from->choice + s->first, l->part + r * PARTS);
  }
  net_run(l->net, l->row, l->rows, l->h, l->parts, l->value);
  const float scale = 1.f / (float)l->batch;
  for (int r = 0; r < l->rows; r++) {
    const Worker *from = &l->from[l->pick[r] / SAMPLES];
    const Sample *s = &from->sample[l->pick[r] % SAMPLES];
    const Parts *option = from->choice + s->first;
    static __thread float p[MOVES];
    float entropy = 0;
    float *slope = l->dp + r * PARTS;
    for (int k = 0; k < l->row[r].parts; k++) slope[l->row[r].part[k]] = 0;
    chances(l->parts + r * PARTS, option, s->options, p);
    for (int k = 0; k < s->options; k++) entropy -= p[k] * logf(p[k] + 1e-9f);
    const float gain = (s->gain - l->mean) / l->spread, ratio = expf(logf(p[s->pick] + 1e-9f) - s->chance);
    const int held = gain > 0 ? ratio > 1 + l->clip : ratio < 1 - l->clip;
    for (int k = 0; k < s->options; k++) {
      float d = held ? 0 : -gain * ratio * ((k == s->pick) - p[k]);
      d += l->entropy * p[k] * (logf(p[k] + 1e-9f) + entropy);
      for (int q = 0; q < PIECES; q++) slope[option[k][q]] += d * scale;
    }
    const float miss = l->value[r] - s->goal;
    l->dv[r] = miss * scale;
    l->loss[0] += miss * miss * scale, l->loss[1] += entropy * scale, l->loss[2] += (float)held * scale;
  }
  net_learn(l->net, l->row, l->rows, l->h, l->dp, l->dv, l->work, &l->grad);
  return NULL;
}

/* Adam, on one slice of the weights for each thread. */
typedef struct { Net *net, *first, *second; Lesson *lesson; int threads, from, to; float shrink, rate; double norm; } Slice;
static void *add_up(void *arg) {
  Slice *s = arg;
  float *g = s->lesson[0].grad.all;
  double norm = 0;
  for (int k = 1; k < s->threads; k++) for (int j = s->from; j < s->to; j++) g[j] += s->lesson[k].grad.all[j];
  for (int j = s->from; j < s->to; j++) norm += g[j] * g[j];
  return s->norm = norm, NULL;
}
static void *update(void *arg) {
  Slice *s = arg;
  const float *g = s->lesson[0].grad.all;
  float *net = s->net->all, *first = s->first->all, *second = s->second->all;
  for (int j = s->from; j < s->to; j++) {
    const float d = g[j] * s->shrink;
    first[j] = 0.9f * first[j] + 0.1f * d, second[j] = 0.999f * second[j] + 0.001f * d * d;
    net[j] -= s->rate * first[j] / (sqrtf(second[j]) + 1e-8f);
  }
  return NULL;
}

static void parallel(void *(*job)(void *), void *each, size_t size, int count) {
  pthread_t thread[THREADS];
  for (int k = 1; k < count; k++) pthread_create(&thread[k], NULL, job, (char *)each + (size_t)k * size);
  job(each);
  for (int k = 1; k < count; k++) pthread_join(thread[k], NULL);
}

static double option(int argc, char **argv, const char *name, double value) {
  for (int k = 1; k + 1 < argc; k++) if (!strcmp(argv[k], name)) return atof(argv[k + 1]);
  return value;
}

int main(int argc, char **argv) {
  if (argc < 2 || argv[1][0] == '-') {
    fprintf(stderr, "usage: train FILE [--minutes 30] [--threads 6] [--hidden 256] [--modules 127] [--rate 0.0003] [--epochs 2] [--seed 1]\n"
                    "Continues from FILE when it exists. Stop early with Ctrl-C: the network is saved first.\n");
    return 2;
  }
  const char *path = argv[1];
  const double minutes = option(argc, argv, "--minutes", 30), rate = option(argc, argv, "--rate", 3e-4);
  int threads = (int)option(argc, argv, "--threads", 6);
  threads = threads < 1 ? 1 : threads > THREADS ? THREADS : threads;
  const int modules = (int)option(argc, argv, "--modules", 127), batch = 4096, epochs = (int)option(argc, argv, "--epochs", 2);
  uint64_t rng = (uint64_t)option(argc, argv, "--seed", 1) + 1000003;
  Net net;
  if (!net_load(&net, path)) {
    FILE *f = fopen(path, "rb");
    if (f) return fclose(f), fprintf(stderr, "%s is not a network this version can read\n", path), 1;
    net = net_new((int)option(argc, argv, "--hidden", 256), draw(&rng));
  }
  signal(SIGINT, on_signal), signal(SIGTERM, on_signal);
  Net past[PAST], first = net_new(net.hidden, 0), second = net_new(net.hidden, 0);
  int kept = 0, steps = 0;
  const int share = batch / threads + 1;
  Worker *worker = calloc((size_t)threads, sizeof *worker);
  Lesson *lesson = calloc((size_t)threads, sizeof *lesson);
  Slice *slice = calloc((size_t)threads, sizeof *slice);
  for (int k = 0; k < threads; k++) {
    worker[k] = (Worker){.net = &net, .rng = draw(&rng), .modules = modules};
    worker[k].sample = malloc(sizeof(Sample) * SAMPLES), worker[k].choice = malloc(sizeof(Parts) * CHOICES);
    lesson[k] = (Lesson){.net = &net, .grad = net_new(net.hidden, 0), .from = worker, .batch = batch, .clip = 0.2f};
    size_t row = (size_t)share * sizeof(float);
    slice[k] = (Slice){.net = &net, .first = &first, .second = &second, .lesson = lesson, .threads = threads,
                       .from = (int)((long)net.size * k / threads), .to = (int)((long)net.size * (k + 1) / threads)};
    lesson[k].row = malloc(sizeof(Row) * (size_t)share), lesson[k].part = malloc(sizeof(uint16_t) * (size_t)share * PARTS);
    lesson[k].h = malloc(row * 2 * (size_t)net.hidden), lesson[k].work = malloc(row * 2 * (size_t)net.hidden);
    lesson[k].parts = malloc(row * PARTS), lesson[k].dp = malloc(row * PARTS), lesson[k].value = malloc(row), lesson[k].dv = malloc(row);
  }
  int *order = malloc(sizeof(int) * (size_t)(SAMPLES * threads));
  const double begin = now();
  double told = begin, played = 0, learned = 0;
  long games = 0, samples = 0;
  for (int turn = 0; !stop; turn++) {
    const double at = now(), done = (at - begin) / (60 * minutes);
    if (done >= 1) break;
    for (int k = 0; k < threads; k++) worker[k].old = kept ? &past[draw(&rng) % (uint64_t)kept] : NULL;
    parallel(self_play, worker, sizeof *worker, threads);
    if (stop) break;
    const double middle = now();
    int total = 0, places[4] = {0};
    double sum = 0, squares = 0;
    for (int k = 0; k < threads; k++) {
      games += worker[k].games;
      places[0] += worker[k].vs_places, places[1] += worker[k].vs_seats, places[2] += worker[k].old_places, places[3] += worker[k].old_seats;
      for (int s = 0; s < worker[k].samples; s++) order[total++] = k * SAMPLES + s, sum += worker[k].sample[s].gain, squares += worker[k].sample[s].gain * worker[k].sample[s].gain;
    }
    samples += total;
    const float mean = (float)(sum / total), spread = sqrtf((float)(squares / total) - mean * mean) + 1e-6f;
    float loss[3] = {0};
    int batches = 0;
    for (int epoch = 0; epoch < epochs; epoch++) {
      for (int k = total - 1; k > 0; k--) {
        int j = (int)(draw(&rng) % (uint64_t)(k + 1)), t = order[k];
        order[k] = order[j], order[j] = t;
      }
      for (int from = 0; from + batch <= total; from += batch, batches++) {
        for (int k = 0; k < threads; k++) {
          int a = batch / threads * k, b = k + 1 == threads ? batch : a + batch / threads;
          lesson[k].pick = order + from + a, lesson[k].rows = b - a, lesson[k].mean = mean, lesson[k].spread = spread;
          lesson[k].entropy = (float)(0.01 * (1 - done) + 0.001);
        }
        parallel(study, lesson, sizeof *lesson, threads);
        parallel(add_up, slice, sizeof *slice, threads);
        double norm = 0;
        for (int k = 0; k < threads; k++) norm += slice[k].norm;
        for (int k = 0; k < threads; k++) for (int j = 0; j < 3; j++) loss[j] += lesson[k].loss[j];
        steps++;
        for (int k = 0; k < threads; k++) {
          slice[k].shrink = norm > 0.25 ? (float)(0.5 / sqrt(norm)) : 1;
          slice[k].rate = (float)(rate * (1 - 0.95 * done) * sqrt(1 - pow(0.999, steps)) / (1 - pow(0.9, steps)));
        }
        parallel(update, slice, sizeof *slice, threads);
      }
    }
    if (turn % 100 == 0) {
      int k = kept < PAST ? kept++ : (int)(draw(&rng) % PAST);
      if (k == kept - 1 && turn / 100 < PAST) past[k] = net_new(net.hidden, 0);
      net_copy(&past[k], &net);
    }
    const double end = now();
    played += middle - at, learned += end - middle;
    if (end - told > 10) {
      printf("%5.1f min  %8ld games  %5.0f games/s  value miss %.3f  entropy %.3f  clipped %.2f  beats its past self at %.0f%% of places  (play %.0f%%)\n",
             (end - begin) / 60, games, (double)games / (end - begin), loss[0] / (float)batches, loss[1] / (float)batches, loss[2] / (float)batches,
             places[1] && places[3] ? 50 + 0.5 * ((double)places[2] / places[3] - (double)places[0] / places[1]) : 0, 100 * played / (played + learned));
      fflush(stdout), told = end;
      if (!net_save(&net, path)) return fprintf(stderr, "cannot write %s\n", path), 1;
    }
  }
  if (!net_save(&net, path)) return fprintf(stderr, "cannot write %s\n", path), 1;
  printf("Saved %s after %ld games and %ld decisions.\n", path, games, samples);
  return 0;
}
