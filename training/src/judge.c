/* Does the network know who is winning? Plays games against itself and compares its value for every seat,
   and the points so far, with who wins in the end. Then fits the chance to win that the coach shows.
   ./judge FILE [games] */
#define main train_main
#include "train.c"
#undef main

typedef struct { long asked, value_right, points_right, chance_right; double v, o, vv, oo, vo; } Verdict;

static void count_age(Verdict *t, const float *value, const int *points, const float *out, int n) {
  int by_value = 0, by_points = 0;
  float best = -9;
  for (int i = 0; i < n; i++) {
    if (value[i] > value[by_value]) by_value = i;
    if (points[i] > points[by_points]) by_points = i;
    if (out[i] > best) best = out[i];
    t->v += value[i], t->o += out[i], t->vv += value[i] * value[i], t->oo += out[i] * out[i], t->vo += value[i] * out[i];
  }
  t->asked++, t->value_right += out[by_value] == best, t->points_right += out[by_points] == best;
}

/* One seat at one decision: the value, ln(players - 1), and whether it won. */
typedef struct { float value, rivals, won; } Case;

/* Logistic regression by Newton's method: chance = 1 / (1 + exp(-(k[0] + k[1] * value + k[2] * rivals))). */
static void fit_chance(const Case *c, long n, double *k) {
  for (int step = 0; step < 12; step++) {
    double m[3][4] = {{0}};
    for (long r = 0; r < n; r++) {
      const double x[3] = {1, c[r].value, c[r].rivals}, p = 1 / (1 + exp(-(k[0] + k[1] * x[1] + k[2] * x[2])));
      for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) m[i][j] += p * (1 - p) * x[i] * x[j];
        m[i][3] += (c[r].won - p) * x[i];
      }
    }
    for (int i = 0; i < 3; i++)
      for (int r = 0; r < 3; r++) if (r != i) {
        const double f = m[r][i] / m[i][i];
        for (int j = i; j < 4; j++) m[r][j] -= f * m[i][j];
      }
    for (int i = 0; i < 3; i++) k[i] += m[i][3] / m[i][i];
  }
}

int main(int argc, char **argv) {
  static Game g;
  static Move all[MOVES], move[SEATS];
  static Price price[MOVES];
  static Parts option[MOVES];
  static float x[INPUTS], parts[PARTS];
  static uint16_t part[2 * PARTS];
  Net net;
  if (argc < 2 || !net_load(&net, argv[1])) return fprintf(stderr, "usage: judge FILE [games]\n"), 1;
  const int games = argc > 2 ? atoi(argv[2]) : 3000;
  float *h = malloc(sizeof(float) * (size_t)(2 * net.hidden));
  uint64_t rng = 7;
  Verdict tally[4] = {{0}};
  double seats[4] = {0};
  /* Half of the games fit the chance and the other half test it. */
  enum { LONGEST = 120 };
  Case *cases = malloc(sizeof(Case) * (size_t)games * SEATS * LONGEST);
  long count_cases = 0, fitted = 0;
  for (int k = 0; k < games; k++) {
    float at[4][SEATS], out[SEATS];
    int then[4][SEATS], full[4] = {0};
    do set_table(&g, 127, &rng); while (g.options & TEAMS);
    const long first = count_cases;
    int turn = 0;
    if (k == games / 2) fitted = count_cases;
    for (; g.asked; turn++) {
      int total[SEATS];
      float value[SEATS];
      for (int i = 0; i < g.n; i++) {
        int column[COLUMNS];
        score(&g, i, column), total[i] = column[COLUMNS - 1];
      }
      int judged = 0;
      for (int m = g.asked; m; m &= m - 1) {
        const int i = __builtin_ctz(m), count = moves(&g, i, all, price);
        Sample s = {0};
        look(&g, i, total, all, price, count, x), parts_of(&g, i, all, price, count, option);
        for (int j = 0; j < INPUTS && s.inputs < SEEN; j++) if (x[j] != 0) s.at[s.inputs] = (uint16_t)j, s.is[s.inputs++] = x[j];
        s.options = (uint16_t)count;
        const Row row = row_of(&s, option, part);
        net_run(&net, &row, 1, h, parts, &value[i]);
        int best = 0;
        for (int j = 1; j < count; j++) if (move_score(parts, option[j]) > move_score(parts, option[best])) best = j;
        move[i] = all[best], judged++;
        if (turn < LONGEST) cases[count_cases++] = (Case){value[i], logf((float)g.n - 1), (float)i};
      }
      /* The first moment of each Age when everyone chooses at once. */
      if (judged == g.n && g.age >= 1 && g.age <= 3 && !full[g.age]) {
        full[g.age] = 1;
        memcpy(at[g.age], value, sizeof value), memcpy(then[g.age], total, sizeof total);
      }
      take_turn(&g, move);
    }
    results(&g, out);
    float most = -9;
    for (int i = 0; i < g.n; i++) if (out[i] > most) most = out[i];
    for (long r = first; r < count_cases; r++) cases[r].won = out[(int)cases[r].won] == most;
    for (int a = 1; a < 4; a++) if (full[a]) count_age(&tally[a], at[a], then[a], out, g.n), seats[a] += g.n, tally[a].chance_right += 1000 / g.n;
  }
  for (int a = 1; a < 4; a++) {
    const Verdict *t = &tally[a];
    const double n = seats[a], r = (t->vo - t->v * t->o / n) / sqrt((t->vv - t->v * t->v / n) * (t->oo - t->o * t->o / n));
    printf("Start of Age %d: its favorite wins %.0f%%, the leader on points %.0f%%, a guess %.0f%%. Value against result: %.2f\n", a,
           100. * t->value_right / t->asked, 100. * t->points_right / t->asked, t->chance_right / 10. / t->asked, r);
  }
  double k[3] = {0}, said[10] = {0}, won[10] = {0}, size[10] = {0};
  fit_chance(cases, fitted, k);
  printf("Chance to win = 1 / (1 + exp(-(%.3f + %.3f * value + %.3f * ln(players - 1))))\n", k[0], k[1], k[2]);
  for (long r = fitted; r < count_cases; r++) {
    const double p = 1 / (1 + exp(-(k[0] + k[1] * cases[r].value + k[2] * cases[r].rivals)));
    const int b = p >= 1 ? 9 : (int)(10 * p);
    said[b] += p, won[b] += cases[r].won, size[b]++;
  }
  for (int b = 0; b < 10; b++) if (size[b]) printf("  said %3.0f%%  won %3.0f%%  of %.0f\n", 100 * said[b] / size[b], 100 * won[b] / size[b], size[b]);
  free(cases);
  return 0;
}
