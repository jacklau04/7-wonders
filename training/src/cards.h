/* Made by tables.py from seven_wonders/engine. Do not edit. */
enum { ISLES = 27, PROJECTS = 15, DEALS = 162 };
enum { C_BERENICE = 119, C_NITOCRIS = 118, C_TELESILLA = 120, C_ARSINOE = 131, C_SOLOMON = 107, C_OCTAVIA = 129, C_CALIGULA = 128, C_SMUGGLERS_CACHE = 132, C_WEST_CLANDESTINE_WHARF = 133, C_EAST_CLANDESTINE_WHARF = 134, C_DECORATORS_GUILD = 70, C_GORGO = 115, C_AGRIPPINA = 117, C_CYNISCA = 116, C_CORNELIA = 121, C_THEANO = 122, C_EURYPYLE = 123, C_PHRYNE = 124, C_MAKEDA = 125, C_AGANICE = 113, C_ENHEDUANNA = 114, C_COURTESANS_GUILD = 183 };
static const Card CARD[CARDS] = {
  {0, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {1}}}, /* 0 Lumber Yard */
  {0, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {2}}}, /* 1 Stone Pit */
  {0, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {4}}}, /* 2 Clay Pool */
  {0, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {8}}}, /* 3 Ore Vein */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {5}}}, /* 4 Tree Farm */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {6}}}, /* 5 Excavation */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {12}}}, /* 6 Clay Pit */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {3}}}, /* 7 Timber Yard */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {9}}}, /* 8 Forest Cave */
  {0, 1, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {10}}}, /* 9 Mine */
  {1, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {32}}}, /* 10 Loom */
  {1, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {16}}}, /* 11 Glassworks */
  {1, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {64}}}, /* 12 Press */
  {2, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {8589934592ull, 0ull, 0ull, 0ull}, {.points = 3}}, /* 13 Well */
  {2, 1, 0, 0, 0, 0, 0, 0, 1, {1}, {2147483648ull, 0ull, 0ull, 0ull}, {.points = 3}}, /* 14 Baths */
  {2, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {140737488355328ull, 0ull, 0ull, 0ull}, {.points = 3}}, /* 15 Altar */
  {2, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {281474976710656ull, 0ull, 0ull, 0ull}, {.points = 3}}, /* 16 Theater */
  {3, 1, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 5}}, /* 17 Tavern */
  {3, 1, 0, 0, 0, 0, 1, 0, 0, {0}, {34359738368ull, 0ull, 0ull, 0ull}, {.trade_side = 2, .trade_goods = 15, .special = 1}}, /* 18 East Trading Post */
  {3, 1, 0, 0, 0, 0, 1, 0, 0, {0}, {34359738368ull, 0ull, 0ull, 0ull}, {.trade_side = 1, .trade_goods = 15, .special = 1}}, /* 19 West Trading Post */
  {3, 1, 0, 0, 0, 0, 1, 0, 0, {0}, {68719476736ull, 0ull, 0ull, 0ull}, {.trade_side = 3, .trade_goods = 112, .special = 1}}, /* 20 Marketplace */
  {4, 1, 0, 0, 0, 0, 0, 0, 1, {0}, {0ull, 0ull, 0ull, 0ull}, {.shields = 1}}, /* 21 Stockade */
  {4, 1, 0, 0, 0, 0, 0, 0, 1, {3}, {0ull, 0ull, 0ull, 0ull}, {.shields = 1}}, /* 22 Barracks */
  {4, 1, 0, 0, 0, 0, 0, 0, 1, {2}, {0ull, 0ull, 0ull, 0ull}, {.shields = 1}}, /* 23 Guard Tower */
  {5, 1, 0, 0, 0, 0, 0, 0, 1, {5}, {10995116277760ull, 0ull, 0ull, 0ull}, {.science = 3}}, /* 24 Apothecary */
  {5, 1, 0, 0, 0, 0, 0, 0, 1, {4}, {21990232555520ull, 0ull, 0ull, 0ull}, {.science = 2}}, /* 25 Workshop */
  {5, 1, 0, 0, 0, 0, 0, 0, 1, {6}, {35201551958016ull, 0ull, 0ull, 0ull}, {.science = 1}}, /* 26 Scriptorium */
  {0, 2, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 2, .makes = {1, 1}}}, /* 27 Sawmill */
  {0, 2, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 2, .makes = {2, 2}}}, /* 28 Quarry */
  {0, 2, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 2, .makes = {4, 4}}}, /* 29 Brickyard */
  {0, 2, 0, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.slots = 2, .makes = {8, 8}}}, /* 30 Foundry */
  {2, 2, 0, 0, 0, 0, 0, 0, 3, {1, 1, 1}, {0ull, 0ull, 0ull, 0ull}, {.points = 5}}, /* 31 Aqueduct */
  {2, 2, 0, 0, 0, 0, 0, 0, 3, {0, 2, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 4}}, /* 32 Temple */
  {2, 2, 0, 0, 0, 0, 0, 0, 3, {0, 3, 3}, {0ull, 0ull, 0ull, 0ull}, {.points = 4}}, /* 33 Statue */
  {2, 2, 0, 0, 0, 0, 0, 0, 3, {2, 2, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 4}}, /* 34 Courthouse */
  {3, 2, 0, 0, 0, 0, 1, 0, 2, {2, 2}, {4503599627370496ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {112}}}, /* 35 Forum */
  {3, 2, 0, 0, 0, 0, 1, 0, 2, {0, 0}, {9007199254740992ull, 0ull, 0ull, 0ull}, {.slots = 1, .makes = {15}}}, /* 36 Caravansery */
  {3, 2, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 3, 1, 1, 0, 0, 0, 0}}}}, /* 37 Vineyard */
  {3, 2, 0, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 3, 2, 2, 0, 0, 0, 0}}}}, /* 38 Bazar */
  {4, 2, 0, 0, 0, 0, 0, 0, 3, {1, 1, 1}, {72057594037927936ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 39 Walls */
  {4, 2, 0, 0, 0, 0, 0, 0, 3, {0, 3, 3}, {144115188075855872ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 40 Training Ground */
  {4, 2, 0, 0, 0, 0, 0, 0, 3, {3, 2, 0}, {0ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 41 Stables */
  {4, 2, 0, 0, 0, 0, 0, 0, 3, {0, 0, 3}, {0ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 42 Archery Range */
  {5, 2, 0, 0, 0, 0, 0, 0, 3, {3, 3, 4}, {1188950301625810944ull, 0ull, 0ull, 0ull}, {.science = 3}}, /* 43 Dispensary */
  {5, 2, 0, 0, 0, 0, 0, 0, 3, {2, 2, 6}, {2882303761517117440ull, 0ull, 0ull, 0ull}, {.science = 2}}, /* 44 Laboratory */
  {5, 2, 0, 0, 0, 0, 0, 0, 3, {1, 1, 5}, {4613937818241073152ull, 0ull, 0ull, 0ull}, {.science = 1}}, /* 45 Library */
  {5, 2, 0, 0, 0, 0, 0, 0, 2, {0, 6}, {9223372036854775808ull, 1ull, 0ull, 0ull}, {.science = 1}}, /* 46 School */
  {2, 3, 0, 0, 0, 0, 0, 0, 6, {2, 2, 3, 4, 6, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 7}}, /* 47 Pantheon */
  {2, 3, 0, 0, 0, 0, 0, 0, 3, {2, 2, 0}, {0ull, 0ull, 0ull, 0ull}, {.points = 5}}, /* 48 Gardens */
  {2, 3, 0, 0, 0, 0, 0, 0, 4, {1, 1, 3, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 6}}, /* 49 Town Hall */
  {2, 3, 0, 0, 0, 0, 0, 0, 7, {0, 1, 2, 3, 4, 5, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 8}}, /* 50 Palace */
  {2, 3, 0, 0, 0, 0, 0, 0, 4, {0, 0, 1, 3}, {0ull, 0ull, 0ull, 0ull}, {.points = 6}}, /* 51 Senate */
  {3, 3, 0, 0, 0, 0, 0, 0, 3, {0, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 1, 1, 1, 0, 0, 0}}}}, /* 52 Haven */
  {3, 3, 0, 0, 0, 0, 0, 0, 2, {1, 4}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 8, 1, 1, 0, 0, 0}}}}, /* 53 Lighthouse */
  {3, 3, 0, 0, 0, 0, 0, 0, 3, {2, 2, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 2, 2, 2, 0, 0, 0}}}}, /* 54 Chamber of Commerce */
  {3, 3, 0, 0, 0, 0, 0, 0, 3, {1, 1, 3}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{2, 1, 0, 3, 1, 0, 0, 0}}}}, /* 55 Arena */
  {4, 3, 0, 0, 0, 0, 0, 0, 4, {3, 3, 3, 2}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 56 Fortifications */
  {4, 3, 0, 0, 0, 0, 0, 0, 4, {1, 1, 1, 3}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 57 Circus */
  {4, 3, 0, 0, 0, 0, 0, 0, 4, {0, 0, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 58 Arsenal */
  {4, 3, 0, 0, 0, 0, 0, 0, 4, {0, 2, 2, 2}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 59 Siege Workshop */
  {5, 3, 0, 0, 0, 0, 0, 0, 4, {2, 2, 5, 6}, {0ull, 0ull, 0ull, 0ull}, {.science = 3}}, /* 60 Lodge */
  {5, 3, 0, 0, 0, 0, 0, 0, 4, {3, 3, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.science = 2}}, /* 61 Observatory */
  {5, 3, 0, 0, 0, 0, 0, 0, 4, {0, 0, 6, 4}, {0ull, 0ull, 0ull, 0ull}, {.science = 1}}, /* 62 University */
  {5, 3, 0, 0, 0, 0, 0, 0, 4, {1, 1, 1, 4}, {0ull, 0ull, 0ull, 0ull}, {.science = 3}}, /* 63 Academy */
  {5, 3, 0, 0, 0, 0, 0, 0, 3, {0, 6, 5}, {0ull, 0ull, 0ull, 0ull}, {.science = 2}}, /* 64 Study */
  {6, 3, 0, 1, 0, 0, 0, 0, 4, {3, 3, 0, 2}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 1, 0, 1, 0, 0, 0}}}}, /* 65 Workers Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 4, {3, 3, 1, 1}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 2, 0, 2, 0, 0, 0}}}}, /* 66 Craftsmen Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 3, {5, 6, 4}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 8, 0, 1, 0, 0, 0}}}}, /* 67 Traders Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 5, {2, 2, 2, 5, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 32, 0, 1, 0, 0, 0}}}}, /* 68 Philosophers Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 3, {2, 2, 4}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 16, 0, 1, 0, 0, 0}}}}, /* 69 Spies Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 4, {3, 3, 1, 5}, {0ull, 0ull, 0ull, 0ull}, {.finish = 7, .special = 1}}, /* 70 Decorators Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 5, {0, 0, 0, 4, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 67, 0, 1, 0, 0, 0}}}}, /* 71 Shipowners Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 5, {0, 0, 3, 3, 6}, {0ull, 0ull, 0ull, 0ull}, {.wild = 1, .special = 1}}, /* 72 Scientists Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 5, {0, 0, 0, 1, 5}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 4, 0, 1, 0, 0, 0}}}}, /* 73 Magistrates Guild */
  {6, 3, 0, 1, 0, 0, 0, 0, 6, {1, 1, 1, 2, 2, 4}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{2, 3, 0, 0, 1, 0, 0, 0}}}}, /* 74 Builders Guild */
  {4, 3, 0, 0, 0, 0, 0, 0, 4, {2, 2, 0, 6}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 75 Castrum */
  {3, 3, 0, 0, 0, 0, 0, 0, 2, {1, 3}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 16, 3, 1, 0, 0, 0}}}}, /* 76 Ludus */
  {8, 0, 1, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 2}}, /* 77 Sappho */
  {8, 0, 1, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 3}}, /* 78 Zenobia */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 4}}, /* 79 Nefertiti */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 5}}, /* 80 Cleopatra */
  {8, 0, 1, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 81 Caesar */
  {8, 0, 1, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.shields = 1}}, /* 82 Hannibal */
  {8, 0, 1, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.science = 3}}, /* 83 Euclid */
  {8, 0, 1, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.science = 1}}, /* 84 Ptolemy */
  {8, 0, 1, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.science = 2}}, /* 85 Pythagoras */
  {8, 0, 1, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 6}}, /* 86 Croesus */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{6, 1, 0, 0, 1, 0, 0, 0}}}}, /* 87 Midas */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{2, 1, 0, 0, 2, 0, 0, 0}}}}, /* 88 Amytis */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 1, 0, 0, 1, 0, 0, 0}}}}, /* 89 Alexander */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 1, 0, 1, 0, 0, 0}}}}, /* 90 Phidias */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 8, 0, 1, 0, 0, 0}}}}, /* 91 Varro */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 32, 0, 1, 0, 0, 0}}}}, /* 92 Hypatia */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 4, 0, 1, 0, 0, 0}}}}, /* 93 Nebuchadnezzar */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 2, 0, 2, 0, 0, 0}}}}, /* 94 Praxiteles */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 64, 0, 2, 0, 0, 0}}}}, /* 95 Hiram */
  {8, 0, 1, 0, 0, 0, 0, 6, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 16, 0, 2, 0, 0, 0}}}}, /* 96 Pericles */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.set_bonus = 3, .special = 1}}, /* 97 Aristotle */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.set_colors = 52, .set_points = 3, .special = 1}}, /* 98 Justinian */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.set_colors = 127, .set_points = 7, .special = 1}}, /* 99 Plato */
  {8, 0, 1, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.nero = 2, .special = 1}}, /* 100 Nero */
  {8, 0, 1, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.income = 2, .income_color = 4, .special = 1}}, /* 101 Xenophon */
  {8, 0, 1, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.income = 2, .income_chain = 1, .special = 1}}, /* 102 Vitruvius */
  {8, 0, 1, 0, 1, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.income = 1, .income_trade = 1, .special = 1}}, /* 103 Hatshepsut */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.bank = 1, .special = 1}}, /* 104 Bilkis */
  {8, 0, 1, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.free_colors = 256, .special = 1}}, /* 105 Maecenas */
  {8, 0, 1, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.free_colors = 64, .special = 1}}, /* 106 Ramses */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.discard = 1, .special = 1}}, /* 107 Solomon */
  {8, 0, 1, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.cheap = 6, .cheap_units = 1, .special = 1}}, /* 108 Archimedes */
  {8, 0, 1, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.cheap = 5, .cheap_units = 1, .special = 1}}, /* 109 Leonidas */
  {8, 0, 1, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.cheap = 3, .cheap_units = 1, .special = 1}}, /* 110 Hammurabi */
  {8, 0, 1, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.cheap = 10, .cheap_units = 1, .special = 1}}, /* 111 Imhotep */
  {8, 0, 1, 0, 1, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.redirect = 1, .special = 1}}, /* 112 Tomyris */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 113 Aganice */
  {8, 0, 1, 0, 1, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 114 Enheduanna */
  {8, 0, 1, 0, 1, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 115 Gorgo */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 116 Cynisca */
  {8, 0, 1, 0, 1, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 117 Agrippina */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 118 Nitocris */
  {8, 0, 1, 0, 1, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 119 Berenice */
  {8, 0, 1, 0, 1, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 120 Telesilla */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 121 Cornelia */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 122 Theano */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 123 Eurypyle */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 124 Phryne */
  {8, 0, 1, 0, 1, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 125 Makeda */
  {8, 0, 3, 0, 0, 1, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 128, 0, 1, 0, 0, 0}}}}, /* 126 Darius */
  {8, 0, 3, 0, 0, 1, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.income = 2, .income_color = 8, .special = 1}}, /* 127 Diocletian */
  {8, 0, 3, 0, 0, 1, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 128 Caligula */
  {8, 0, 3, 0, 0, 1, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 129 Octavia */
  {8, 0, 3, 0, 0, 1, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.diplomacy = 1, .points = 2, .special = 1}}, /* 130 Aspasia */
  {8, 0, 3, 0, 0, 1, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 4}}, /* 131 Arsinoe */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 132 Smugglers Cache */
  {7, 1, 2, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 133 West Clandestine Wharf */
  {7, 1, 2, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {0}}, /* 134 East Clandestine Wharf */
  {7, 1, 2, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.private_slot = 2, .special = 1}}, /* 135 Secret Warehouse */
  {7, 1, 2, 0, 0, 0, 0, 1, 1, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 4}}, /* 136 City Gates */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .grant = 1, .grant_scope = 4, .special = 1}}, /* 137 Customs */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 6, .grant = 1, .grant_scope = 4, .special = 1}}, /* 138 Dive */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 3, .plunder = 1, .plunder_scope = 4, .special = 1}}, /* 139 Opium Stash */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.points = 2, .plunder = 1, .plunder_scope = 4, .special = 1}}, /* 140 Hideout */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.token = 1, .debt = 1, .debt_scope = 2, .special = 1}}, /* 141 Raider Camp */
  {7, 1, 2, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 1, 0, 0, 2, 0, 1, 0}}}}, /* 142 Cells */
  {7, 1, 2, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.shields = 2}}, /* 143 Militia */
  {7, 1, 2, 0, 0, 0, 0, 0, 1, {2}, {0ull, 0ull, 0ull, 0ull}, {.points = 1, .diplomacy = 1, .special = 1}}, /* 144 Residence */
  {7, 1, 2, 0, 0, 0, 0, 1, 1, {3}, {0ull, 0ull, 0ull, 0ull}, {.copy_science = 1, .special = 1}}, /* 145 Pigeonhole */
  {7, 2, 2, 0, 0, 0, 0, 0, 2, {3, 5}, {0ull, 0ull, 0ull, 0ull}, {.private_slot = 1, .special = 1}}, /* 146 Black Market */
  {7, 2, 2, 0, 0, 0, 0, 1, 1, {6}, {0ull, 0ull, 0ull, 0ull}, {.points = 2, .cheap = 10, .cheap_units = 99, .special = 1}}, /* 147 Architect Firm */
  {7, 2, 2, 0, 0, 0, 0, 2, 3, {0, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 6}}, /* 148 Tabularium */
  {7, 2, 2, 0, 0, 0, 0, 0, 3, {1, 2, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 6, .grant = 2, .grant_scope = 4, .special = 1}}, /* 149 Trade Center */
  {7, 2, 2, 0, 0, 0, 0, 1, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 9, .grant = 2, .grant_scope = 4, .special = 1}}, /* 150 Gambling Den */
  {7, 2, 2, 0, 0, 0, 0, 0, 1, {6}, {0ull, 0ull, 0ull, 0ull}, {.coins = 4, .plunder = 3, .plunder_scope = 4, .special = 1}}, /* 151 Opium Den */
  {7, 2, 2, 0, 0, 0, 0, 0, 2, {0, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 3, .plunder = 2, .plunder_scope = 4, .special = 1}}, /* 152 Lair */
  {7, 2, 2, 0, 0, 0, 0, 0, 3, {1, 5, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .per = 1, .per_what = 5, .per_scope = 4, .special = 1}}, /* 153 Sepulcher */
  {7, 2, 2, 0, 0, 0, 0, 1, 2, {3, 2}, {0ull, 0ull, 0ull, 0ull}, {.token = 3, .debt = 1, .debt_scope = 2, .special = 1}}, /* 154 Raider Fort */
  {7, 2, 2, 0, 0, 0, 0, 2, 2, {0, 3}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 1, 0, 0, 3, 0, 3, 0}}}}, /* 155 Guardhouse */
  {7, 2, 2, 0, 0, 0, 0, 4, 1, {6}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3}}, /* 156 Mercenaries */
  {7, 2, 2, 0, 0, 0, 0, 0, 2, {2, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 2, .diplomacy = 1, .special = 1}}, /* 157 Consulate */
  {7, 2, 2, 0, 0, 0, 0, 2, 2, {1, 2}, {0ull, 0ull, 0ull, 0ull}, {.copy_science = 1, .special = 1}}, /* 158 Band of Spies */
  {7, 2, 2, 0, 0, 0, 0, 2, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.discard = 1, .special = 1}}, /* 159 Forging Agency */
  {7, 3, 2, 0, 0, 0, 0, 2, 6, {1, 1, 2, 2, 4, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 8}}, /* 160 Capitol */
  {7, 3, 2, 0, 0, 0, 0, 0, 5, {0, 0, 2, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 8, .grant = 3, .grant_scope = 4, .special = 1}}, /* 161 Mint */
  {7, 3, 2, 0, 0, 0, 0, 0, 2, {0, 4}, {0ull, 0ull, 0ull, 0ull}, {.coins = 5, .plunder = 5, .plunder_scope = 4, .special = 1}}, /* 162 Opium Distillery */
  {7, 3, 2, 0, 0, 0, 0, 0, 4, {0, 0, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .plunder = 3, .plunder_scope = 4, .special = 1}}, /* 163 Brotherhood */
  {7, 3, 2, 0, 0, 0, 0, 0, 4, {0, 2, 4, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .per = 1, .per_what = 2, .per_scope = 4, .special = 1}}, /* 164 Chamber of Builders */
  {7, 3, 2, 0, 0, 0, 0, 0, 5, {2, 2, 1, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 5, .per = 1, .per_what = 5, .per_scope = 4, .special = 1}}, /* 165 Cenotaph */
  {7, 3, 2, 0, 0, 0, 0, 0, 2, {1, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 1, 128, 1, 1, 0, 0, 0}}}}, /* 166 Secret Network */
  {7, 3, 2, 0, 0, 0, 0, 0, 4, {0, 0, 3, 3}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 1, 0, 1, 1, 0, 0, 0}}}}, /* 167 Slave Market */
  {7, 3, 2, 0, 0, 0, 0, 2, 3, {1, 1, 5}, {0ull, 0ull, 0ull, 0ull}, {.token = 5, .debt = 1, .debt_scope = 2, .special = 1}}, /* 168 Raider Garrison */
  {7, 3, 2, 0, 0, 0, 0, 2, 4, {3, 3, 2, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 1, 0, 0, 4, 0, 5, 0}}}}, /* 169 Prison */
  {7, 3, 2, 0, 0, 0, 0, 5, 1, {5}, {0ull, 0ull, 0ull, 0ull}, {.shields = 5}}, /* 170 Contingent */
  {7, 3, 2, 0, 0, 0, 0, 0, 3, {1, 6, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 2, .diplomacy = 1, .special = 1}}, /* 171 Embassy */
  {7, 3, 2, 0, 0, 0, 0, 0, 3, {1, 0, 5}, {0ull, 0ull, 0ull, 0ull}, {.cash_defeats = 3, .special = 1}}, /* 172 Memorial */
  {7, 3, 2, 0, 0, 0, 0, 3, 3, {3, 3, 4}, {0ull, 0ull, 0ull, 0ull}, {.copy_science = 1, .special = 1}}, /* 173 Torture Chamber */
  {6, 3, 16, 1, 0, 0, 0, 0, 6, {3, 3, 3, 2, 6, 5}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 64, 0, 3, 0, 0, 0}}}}, /* 174 Architects Guild */
  {6, 3, 16, 1, 0, 0, 0, 0, 4, {1, 2, 0, 3}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{6, 2, 0, 0, 1, 10, 0, 0}}}}, /* 175 Gamers Guild */
  {6, 3, 16, 1, 0, 0, 0, 0, 5, {2, 2, 0, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{5, 2, 0, 0, 1, 0, 0, 0}}}}, /* 176 Mourners Guild */
  {6, 3, 18, 1, 0, 0, 0, 0, 4, {1, 1, 0, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 128, 0, 1, 0, 0, 0}}}}, /* 177 Shadow Guild */
  {6, 3, 18, 1, 0, 0, 0, 0, 5, {3, 3, 3, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 5, .plunder = 3, .plunder_scope = 4, .special = 1}}, /* 178 Forgers Guild */
  {6, 3, 17, 1, 0, 0, 0, 0, 4, {0, 1, 4, 6}, {0ull, 0ull, 0ull, 0ull}, {.tallies = 1, .tally = {{1, 2, 256, 0, 1, 0, 0, 0}}}}, /* 179 Diplomats Guild */
  {6, 3, 24, 1, 0, 0, 0, 0, 5, {0, 1, 3, 2, 6}, {0ull, 0ull, 0ull, 0ull}, {.pawn_set = 7, .special = 1}}, /* 180 Engineers Guild */
  {8, 0, 17, 0, 0, 0, 0, 4, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.fewer = 7, .special = 1}}, /* 181 Louis */
  {8, 0, 17, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.war_choice = 1, .special = 1}}, /* 182 Cédrick & Thomas */
  {6, 3, 17, 1, 0, 0, 0, 0, 4, {0, 2, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.copy_leader = 1, .special = 1}}, /* 183 Courtesans Guild */
  {6, 3, 16, 1, 0, 0, 0, 0, 5, {1, 1, 2, 2, 0}, {0ull, 0ull, 0ull, 0ull}, {.variety = 1, .special = 1}}, /* 184 Societas Pictorium */
  {8, 0, 17, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.stevie = 1, .special = 1}}, /* 185 Stevie */
  {8, 0, 17, 0, 0, 0, 0, 5, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.freeze = 1, .special = 1}}, /* 186 Esteban */
  {8, 0, 17, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.swap = 1, .special = 1}}, /* 187 Wil */
  {8, 0, 49, 0, 0, 0, 0, 3, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.tile_coins = 3, .tile_points = 1, .special = 1}}, /* 188 Nimrod */
  {4, 1, 64, 0, 0, 0, 0, 0, 1, {6}, {0ull, 0ull, 0ull, 0ull}, {.shields = 1, .board = -2, .special = 1}}, /* 189 Pontoon */
  {4, 2, 64, 0, 0, 0, 0, 0, 3, {2, 4, 5}, {0ull, 0ull, 0ull, 0ull}, {.shields = 2, .board = 2, .special = 1}}, /* 190 Ballista */
  {4, 3, 64, 0, 0, 0, 0, 0, 5, {0, 0, 0, 6, 5}, {0ull, 0ull, 0ull, 0ull}, {.shields = 3, .board = -2, .special = 1}}, /* 191 Pier */
  {4, 1, 64, 0, 0, 0, 0, 0, 1, {4}, {0ull, 0ull, 0ull, 0ull}, {.naval = 1, .special = 1}}, /* 192 Coastal Defenses */
  {4, 2, 64, 0, 0, 0, 0, 0, 2, {2, 6}, {0ull, 0ull, 0ull, 0ull}, {.naval = 2, .special = 1}}, /* 193 Fortified Port */
  {4, 3, 64, 0, 0, 0, 0, 0, 4, {1, 1, 2, 4}, {0ull, 0ull, 0ull, 0ull}, {.naval = 3, .special = 1}}, /* 194 Coastal Fortifications */
  {2, 1, 64, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.moves = 1, .special = 1}}, /* 195 Dry Hold */
  {2, 1, 64, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.moves = 1, .special = 1}}, /* 196 Construction Zone */
  {2, 2, 64, 0, 0, 0, 0, 0, 2, {3, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 2, .moves = 1, .special = 1}}, /* 197 Ship Repair */
  {2, 2, 64, 0, 0, 0, 0, 0, 3, {0, 0, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 3, .moves = 1, .special = 1}}, /* 198 Boathouse */
  {2, 3, 64, 0, 0, 0, 0, 0, 4, {0, 1, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .moves = 1, .special = 1}}, /* 199 Harbor Master’s Office */
  {2, 3, 64, 0, 0, 0, 0, 0, 5, {1, 1, 0, 2, 6}, {0ull, 0ull, 0ull, 0ull}, {.points = 5, .moves = 1, .special = 1}}, /* 200 Naval Headquarters */
  {3, 1, 64, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 3, .pirates = 1, .special = 1}}, /* 201 Pirate Hideout */
  {3, 2, 64, 0, 0, 0, 0, 0, 0, {0}, {0ull, 0ull, 0ull, 0ull}, {.coins = 6, .pirates = 1, .special = 1}}, /* 202 Pirate’s Den */
  {3, 3, 64, 0, 0, 0, 0, 0, 2, {0, 4}, {0ull, 0ull, 0ull, 0ull}, {.points = 4, .pirates = 1, .special = 1}}, /* 203 Pirate Crew */
  {3, 1, 64, 0, 0, 0, 0, 0, 1, {5}, {0ull, 0ull, 0ull, 0ull}, {.far_side = 2, .far_count = 1, .special = 1}}, /* 204 Eastern Emporium */
  {3, 2, 64, 0, 0, 0, 0, 0, 2, {3, 6}, {0ull, 0ull, 0ull, 0ull}, {.far_side = 1, .far_count = 2, .special = 1}}, /* 205 Western Emporium */
  {3, 3, 64, 0, 0, 0, 0, 0, 4, {3, 3, 1, 2}, {0ull, 0ull, 0ull, 0ull}, {.level_points = 2, .special = 1}}, /* 206 Port Customs */
  {5, 1, 64, 0, 0, 0, 0, 0, 1, {1}, {0ull, 0ull, 0ull, 0ull}, {.island = 1, .special = 1}}, /* 207 Helmsman’s Rest */
  {5, 2, 64, 0, 0, 0, 0, 0, 2, {0, 2}, {0ull, 0ull, 0ull, 0ull}, {.island = 2, .special = 1}}, /* 208 Cartographer’s Office */
  {5, 3, 64, 0, 0, 0, 0, 0, 4, {3, 3, 0, 6}, {0ull, 0ull, 0ull, 0ull}, {.island = 3, .special = 1}}, /* 209 Nautical Archives */
  {5, 1, 64, 0, 0, 0, 0, 0, 1, {2}, {0ull, 0ull, 0ull, 0ull}, {.majority = 1, .special = 1}}, /* 210 Cabinet of Explorers */
  {5, 2, 64, 0, 0, 0, 0, 0, 3, {1, 3, 4}, {0ull, 0ull, 0ull, 0ull}, {.majority = 1, .special = 1}}, /* 211 Navigation Firm */
  {5, 3, 64, 0, 0, 0, 0, 0, 5, {2, 2, 1, 3, 5}, {0ull, 0ull, 0ull, 0ull}, {.majority = 1, .special = 1}}, /* 212 Circle of Captains */
};
static const uint8_t DEAL[DEALS][3] = {{1, 0, 3}, {1, 0, 4}, {1, 1, 3}, {1, 1, 5}, {1, 2, 3}, {1, 2, 5}, {1, 3, 3}, {1, 3, 4}, {1, 4, 6}, {1, 5, 4}, {1, 6, 3}, {1, 7, 3}, {1, 8, 5}, {1, 9, 6}, {1, 10, 3}, {1, 10, 6}, {1, 11, 3}, {1, 11, 6}, {1, 12, 3}, {1, 12, 6}, {1, 13, 4}, {1, 13, 7}, {1, 14, 3}, {1, 14, 7}, {1, 15, 3}, {1, 15, 5}, {1, 16, 3}, {1, 16, 6}, {1, 17, 4}, {1, 17, 5}, {1, 17, 7}, {1, 18, 3}, {1, 18, 7}, {1, 19, 3}, {1, 19, 7}, {1, 20, 3}, {1, 20, 6}, {1, 21, 3}, {1, 21, 7}, {1, 22, 3}, {1, 22, 5}, {1, 23, 3}, {1, 23, 4}, {1, 24, 3}, {1, 24, 5}, {1, 25, 3}, {1, 25, 7}, {1, 26, 3}, {1, 26, 4}, {2, 27, 3}, {2, 27, 4}, {2, 28, 3}, {2, 28, 4}, {2, 29, 3}, {2, 29, 4}, {2, 30, 3}, {2, 30, 4}, {2, 10, 3}, {2, 10, 5}, {2, 11, 3}, {2, 11, 5}, {2, 12, 3}, {2, 12, 5}, {2, 31, 3}, {2, 31, 7}, {2, 32, 3}, {2, 32, 6}, {2, 33, 3}, {2, 33, 7}, {2, 34, 3}, {2, 34, 5}, {2, 35, 3}, {2, 35, 6}, {2, 35, 7}, {2, 36, 3}, {2, 36, 5}, {2, 36, 6}, {2, 37, 3}, {2, 37, 6}, {2, 38, 4}, {2, 38, 7}, {2, 39, 3}, {2, 39, 7}, {2, 40, 4}, {2, 40, 6}, {2, 40, 7}, {2, 41, 3}, {2, 41, 5}, {2, 42, 3}, {2, 42, 6}, {2, 43, 3}, {2, 43, 4}, {2, 44, 3}, {2, 44, 5}, {2, 45, 3}, {2, 45, 6}, {2, 46, 3}, {2, 46, 7}, {3, 47, 3}, {3, 47, 6}, {3, 48, 3}, {3, 48, 4}, {3, 49, 3}, {3, 49, 6}, {3, 50, 3}, {3, 50, 7}, {3, 51, 3}, {3, 51, 5}, {3, 52, 3}, {3, 52, 4}, {3, 53, 3}, {3, 53, 6}, {3, 54, 4}, {3, 54, 6}, {3, 55, 3}, {3, 55, 5}, {3, 56, 3}, {3, 56, 7}, {3, 57, 4}, {3, 57, 6}, {3, 58, 3}, {3, 58, 5}, {3, 59, 3}, {3, 59, 5}, {3, 60, 3}, {3, 60, 6}, {3, 61, 3}, {3, 61, 7}, {3, 62, 3}, {3, 62, 4}, {3, 63, 3}, {3, 63, 7}, {3, 64, 3}, {3, 64, 5}, {3, 75, 4}, {3, 75, 7}, {3, 76, 5}, {3, 76, 7}, {1, 189, 4}, {2, 190, 4}, {3, 191, 4}, {1, 192, 3}, {2, 193, 3}, {3, 194, 3}, {1, 195, 3}, {1, 196, 3}, {2, 197, 3}, {2, 198, 3}, {3, 199, 3}, {3, 200, 3}, {1, 201, 3}, {2, 202, 3}, {3, 203, 3}, {1, 204, 4}, {2, 205, 4}, {3, 206, 3}, {1, 207, 3}, {2, 208, 3}, {3, 209, 3}, {1, 210, 3}, {2, 211, 3}, {3, 212, 3}};
static const struct { uint8_t level; Fx fx; } ISLE[ISLES] = {
  {1, {.slots = 1, .makes = {9}}}, /* Overgrown Island */
  {1, {.slots = 1, .makes = {6}}}, /* Virgin Island */
  {1, {.shields = 1}}, /* Bronze Island */
  {1, {.naval = 1, .special = 1}}, /* Whistling Island */
  {1, {.fleet_power = 1, .special = 1}}, /* Foggy Island */
  {1, {.fleet = 3, .special = 1}}, /* Topaz Island */
  {1, {.fleet = 2, .special = 1}}, /* Amber Island */
  {1, {.fleet_power = 16, .special = 1}}, /* Lost Island */
  {1, {.points = 3}}, /* Inhabited Island */
  {2, {.slots = 1, .makes = {112}}}, /* Abandoned Oasis */
  {2, {.shields = 2}}, /* Iron Island */
  {2, {.naval = 2, .special = 1}}, /* Windy Island */
  {2, {.fleet_power = 2, .special = 1}}, /* Forgotten Island */
  {2, {.fleet_power = 4, .special = 1}}, /* Ancient Island */
  {2, {.moves = 2, .special = 1}}, /* Stormy Island */
  {2, {.fleet_power = 8, .special = 1}}, /* Wonderous Island */
  {2, {.points = 5}}, /* Oasis of Statues */
  {2, {.points = 3, .pirates = 1, .special = 1}}, /* Pirate Oasis */
  {3, {.shields = 3}}, /* Scarlet Island */
  {3, {.naval = 3, .special = 1}}, /* Breezy Island */
  {3, {.moves = 3, .special = 1}}, /* Torrential Island */
  {3, {.wild = 1, .special = 1}}, /* Golden Island */
  {3, {.majority = 1, .special = 1}}, /* Emerald Island */
  {3, {.points = 7}}, /* Royal Island */
  {3, {.level_points = 2, .special = 1}}, /* Lush Island */
  {3, {.best_color = 1, .special = 1}}, /* Rainbow Island */
  {3, {.island_points = 2, .special = 1}}, /* Sheltered Island */
};
static const Project PROJECT[PROJECTS] = {
  {1, 1, 1, 0, 0, {.tallies = 1, .tally = {{2, 1, 0, 0, 1, 0, 0, 0}}}}, /* Belvedere */
  {1, 1, 5, 0, 0, {.token = 3, .special = 1}}, /* Outpost */
  {1, 1, 0, 2, 0, {.coins = 4}}, /* Money Changer */
  {1, 2, 4, 0, 0, {.set_colors = 3, .set_points = 2, .special = 1}}, /* Artisan District */
  {1, 2, 2, 0, 0, {.shields = 1}}, /* Curtain Wall */
  {2, 2, 0, 5, 0, {.coins = 7}}, /* Auction House */
  {2, 3, 3, 0, 0, {.slots = 1, .makes = {15}}}, /* River Port */
  {2, 3, 6, 0, 0, {.slots = 1, .makes = {112}}}, /* Factory */
  {2, 2, 5, 0, 0, {.token = 5, .special = 1}}, /* Staging Camp */
  {2, 3, 1, 0, 0, {.tallies = 1, .tally = {{1, 1, 4, 0, 1, 0, 0, 0}}}}, /* Amphitheater */
  {3, 3, 0, 9, 0, {.coins = 15}}, /* Gold Reserves */
  {3, 5, 5, 0, 0, {.token = 5, .cash_defeats = 1, .special = 1}}, /* Military School */
  {3, 5, 3, 0, 0, {.variety = 1, .special = 1}}, /* Archives */
  {3, 5, 0, 0, 2, {.shields = 3}}, /* Concentric Castle */
  {3, 6, 4, 0, 0, {.repeat_guild = 1, .special = 1}}, /* Agora */
};
static const Board BOARD[BOARDS][2] = {
  {{0, 8, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 0}, {.points = 3}}},
    {{0, 3, {2, 2, 2}, {.shields = 2}}},
    {{0, 4, {3, 3, 3, 3}, {.points = 7}}}}},
   {0, 8, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 3, {1, 1, 1}, {.shields = 1, .points = 3, .coins = 3}}},
    {{0, 4, {3, 3, 3, 3}, {.shields = 1, .points = 4, .coins = 4}}}}}}, /* The Colossus of Rhodes */
  {{0, 16, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 1}, {.points = 3}}},
    {{0, 2, {3, 3}, {.slots = 1, .makes = {15}}}},
    {{0, 2, {6, 5}, {.points = 7}}}}},
   {0, 16, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 2}, {.slots = 1, .makes = {15}}}},
    {{0, 3, {3, 3, 3}, {.slots = 1, .makes = {112}}}},
    {{0, 4, {0, 0, 0, 0}, {.points = 7}}}}}}, /* The Lighthouse of Alexandria */
  {{0, 64, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 2}, {.points = 3}}},
    {{0, 2, {0, 0}, {.coins = 9}}},
    {{0, 3, {3, 3, 4}, {.points = 7}}}}},
   {0, 64, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 1}, {.points = 2, .coins = 4}}},
    {{0, 2, {0, 0}, {.points = 3, .coins = 4}}},
    {{0, 3, {3, 3, 5}, {.points = 5, .coins = 4}}}}}}, /* The Temple of Artemis in Ephesus */
  {{0, 1, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 2}, {.points = 3}}},
    {{0, 3, {3, 3, 5}, {.wild = 1, .special = 1}}},
    {{0, 4, {0, 0, 0, 0}, {.points = 7}}}}},
   {0, 1, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 2, {1, 1}, {.last = 1, .special = 1}}},
    {{0, 4, {2, 2, 2, 4}, {.wild = 1, .special = 1}}}}}}, /* The Hanging Gardens of Babylon */
  {{0, 4, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 1}, {.points = 3}}},
    {{0, 2, {0, 0}, {.olympia = 1, .special = 1}}},
    {{0, 3, {2, 2, 2}, {.points = 7}}}}},
   {0, 4, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {3, 3}, {.points = 2, .olympia = 2, .special = 1}}},
    {{0, 3, {2, 2, 2}, {.points = 3, .olympia = 4, .special = 1}}},
    {{0, 3, {4, 6, 5}, {.points = 5}}}}}}, /* The Statue of Zeus in Olympia */
  {{0, 32, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {3, 3}, {.points = 3}}},
    {{0, 2, {4, 6}, {.discard = 1, .special = 1}}},
    {{0, 3, {1, 1, 1}, {.points = 7}}}}},
   {0, 32, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 2}, {.points = 2, .discard = 1, .special = 1}}},
    {{0, 2, {4, 6}, {.points = 1, .discard = 1, .special = 1}}},
    {{0, 3, {0, 0, 0}, {.discard = 1, .special = 1}}}}}}, /* The Mausoleum of Halicarnassus */
  {{0, 2, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 0}, {.points = 3}}},
    {{0, 3, {2, 2, 5}, {.points = 5}}},
    {{0, 4, {1, 1, 1, 1}, {.points = 7}}}}},
   {0, 2, 4, 0, 0, {0}, {1, 1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 0}, {.points = 3}}},
    {{0, 3, {1, 1, 1}, {.points = 5}}},
    {{0, 3, {2, 2, 2}, {.points = 5}}},
    {{0, 5, {6, 1, 1, 1, 1}, {.points = 7}}}}}}, /* The Pyramids of Giza */
  {{1, 0, 2, 0, 0, {.free_colors = 256, .special = 1}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 3, {2, 0, 3}, {.points = 4}}},
    {{0, 4, {1, 1, 2, 5}, {.points = 6}}}}},
   {1, 0, 3, 0, 0, {.leader_off = 2, .leader_off_near = 1, .special = 1}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 2}, {.coins = 5, .draw_leaders = 4, .special = 1}}},
    {{0, 3, {1, 2, 4}, {.points = 3, .recruit = 1, .special = 1}}},
    {{0, 3, {1, 1, 6}, {.points = 3, .recruit = 1, .special = 1}}}}}}, /* The Colosseum of Rome */
  {{2, 4, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 1}, {.points = 3}}},
    {{5, 0, {0}, {.points = 7}}},
    {{0, 4, {1, 1, 0, 6}, {.points = 7}}}}},
   {2, 4, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 4, {3, 3, 2, 2}, {.points = 3, .plunder = 2, .plunder_scope = 4, .special = 1}}},
    {{10, 0, {0}, {.points = 14}}}}}}, /* The Al-Khazneh of Petra */
  {{2, 2, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {3, 2}, {.points = 3}}},
    {{0, 3, {0, 0, 6}, {.diplomacy = 1, .points = 2, .special = 1}}},
    {{0, 4, {2, 2, 4, 5}, {.points = 7}}}}},
   {2, 2, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 4, {6, 4, 0, 3}, {.diplomacy = 1, .points = 3, .special = 1}}},
    {{0, 4, {5, 2, 3, 3}, {.diplomacy = 1, .points = 4, .special = 1}}}}}}, /* The Hagia Sophia of Byzantium */
  {{4, 32, 4, 1, 0, {0}, {1, 1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {0, 0}, {.coins = 8}}},
    {{0, 3, {6, 4, 2}, {.wild = 1, .special = 1}}},
    {{0, 3, {1, 1, 1}, {.shields = 2}}},
    {{0, 3, {3, 3, 3}, {.discard = 1, .discard_order = 1, .special = 1}}}}},
   {4, 32, 4, 1, 0, {0}, {1, 1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {6, 0}, {.coins = 8, .grant = 2, .grant_scope = 2, .special = 1}}},
    {{0, 3, {3, 2, 2}, {.copy_science = 1, .special = 1}}},
    {{0, 3, {6, 0, 0}, {.diplomacy = 1, .plunder = 2, .plunder_scope = 4, .special = 1}}},
    {{0, 2, {1, 1}, {.private_slot = 1, .special = 1}}}}}}, /* The Great Wall */
  {{1, 64, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 2}, {.points = 3}}},
    {{0, 2, {0, 3}, {.points = 5}}},
    {{0, 4, {1, 1, 4, 5}, {.bury = 1, .special = 1}}}}},
   {1, 64, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 3, {5, 2, 2}, {.bury = 1, .special = 1}}},
    {{0, 3, {4, 0, 0}, {.bury = 1, .special = 1}}}}}}, /* Abu Simbel */
  {{4, 1, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {3, 2}, {.points = 3}}},
    {{0, 3, {6, 2, 2}, {.points = 5}}},
    {{0, 4, {0, 0, 0, 5}, {.tallies = 1, .tally = {{7, 1, 1, 0, 2, 0, 0, 2}}}}}}},
   {4, 1, 2, 0, 0, {0}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 3, {3, 3, 3}, {.tallies = 1, .tally = {{7, 1, 1, 1, 1, 0, 0, 2}}}}},
    {{0, 4, {2, 2, 2, 6}, {.under = 1, .special = 1}}}}}}, /* Stonehenge */
  {{4, 0, 3, 0, 4, {0}, {0, 0, 0}, {{1, 1}, {2, 2}, {1, 0}},
   {{{0, 0, {0}, {0}}},
    {{0, 0, {0}, {0}}},
    {{0, 0, {0}, {0}}}}},
   {4, 0, 1, 0, 4, {0}, {1}, {{0, 0}},
   {{{0, 7, {0, 1, 3, 2, 4, 5, 6}, {.coins = 7, .points = 7, .shields = 1}}}}}}, /* Manneken Pis */
  {{8, 8, 3, 0, 0, {0}, {1, 2, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 1}, {.points = 3}}},
    {{0, 3, {3, 3, 6}, {.coins = 7, .points = 2}}, {0, 3, {3, 3, 6}, {.shields = 1, .points = 2}}},
    {{0, 3, {2, 2, 2}, {.points = 7}}}}},
   {8, 8, 2, 0, 0, {0}, {2, 2}, {{0, 0}, {0, 0}},
   {{{0, 3, {0, 0, 2}, {.coins = 6, .points = 3}}, {0, 3, {0, 0, 2}, {.shields = 1, .points = 3}}},
    {{0, 4, {3, 3, 3, 6}, {.shields = 2, .points = 4}}, {0, 4, {0, 0, 0, 5}, {.wild = 1, .points = 4, .special = 1}}}}}}, /* The Harbor of Carthage */
  {{8, 1, 3, 0, 0, {0}, {1, 3, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {1, 3}, {.points = 3}}},
    {{0, 3, {1, 1, 2}, {.pawn = 1, .special = 1}}, {0, 3, {1, 1, 2}, {.pawn = 2, .special = 1}}, {0, 3, {1, 1, 2}, {.pawn = 3, .special = 1}}},
    {{0, 4, {0, 0, 0, 6}, {.points = 7}}}}},
   {8, 1, 3, 0, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 4}, {.pawn = 1, .points = 2, .special = 1}}},
    {{0, 3, {3, 3, 5}, {.pawn = 2, .points = 3, .special = 1}}},
    {{0, 4, {1, 1, 1, 6}, {.pawn = 3, .points = 4, .special = 1}}}}}}, /* The Ziggurat of Ur */
  {{17, 0, 3, 0, 0, {.harbor = 1, .special = 1}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {2, 0}, {.points = 3}}},
    {{0, 3, {3, 3, 3}, {.coins = 7, .plunder = 2, .plunder_scope = 4, .special = 1}}},
    {{0, 4, {1, 1, 4, 6}, {.points = 7}}}}},
   {17, 0, 2, 0, 0, {.harbor = 1, .special = 1}, {1, 1}, {{0, 0}, {0, 0}},
   {{{0, 2, {0, 5}, {.draw_leaders = 1, .recruit = 1, .special = 1}}},
    {{0, 4, {3, 3, 3, 6}, {.points = 5, .shields = 2}}}}}}, /* The Island of Catan */
  {{64, 16, 3, 1, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 3, {1, 1, 3}, {.moves = 1, .naval = 1, .special = 1}}},
    {{0, 3, {3, 3, 5}, {.moves = 1, .points = 3, .special = 1}}},
    {{0, 3, {0, 0, 6}, {.moves = 1, .shields = 1, .special = 1}}}}},
   {64, 16, 3, 1, 0, {0}, {1, 1, 1}, {{0, 0}, {0, 0}, {0, 0}},
   {{{0, 2, {3, 2}, {.coins = 6, .pirates = 1, .special = 1}}},
    {{0, 3, {3, 3, 0}, {.moves = 2, .special = 1}}},
    {{0, 3, {0, 0, 6}, {.shields = 1, .naval = 1, .special = 1}}}}}}, /* Siracusa */
};
static const Yard YARD[7] = { /* the linked fleet; each step's coins, or its one or two resources as bits */
  {0, {{{0, 1, 0}, {0, 64, 0}, {0, 2, 4}, {0, 2, 16}, {0, 1, 8}, {0, 16, 32}}, {{0, 2, 0}, {0, 32, 0}, {0, 1, 8}, {0, 4, 64}, {0, 2, 4}, {0, 16, 64}}, {{0, 4, 0}, {0, 16, 0}, {0, 2, 8}, {0, 8, 32}, {0, 1, 4}, {0, 64, 32}}, {{0, 8, 0}, {2, 0}, {0, 1, 4}, {3, 0}, {0, 2, 8}, {4, 0}}}},
  {0, {{{0, 2, 0}, {0, 64, 0}, {0, 2, 4}, {0, 4, 32}, {0, 1, 8}, {0, 16, 32}}, {{0, 8, 0}, {0, 16, 0}, {0, 1, 8}, {0, 8, 64}, {0, 4, 2}, {0, 64, 16}}, {{0, 1, 0}, {0, 32, 0}, {0, 4, 8}, {0, 2, 16}, {0, 1, 2}, {0, 64, 32}}, {{0, 4, 0}, {2, 0}, {0, 1, 2}, {3, 0}, {0, 4, 8}, {4, 0}}}},
  {1, {{{0, 8, 0}, {0, 32, 0}, {0, 4, 1}, {0, 1, 64}, {0, 2, 8}, {0, 16, 64}}, {{0, 4, 0}, {0, 16, 0}, {0, 2, 8}, {0, 8, 16}, {0, 1, 4}, {0, 32, 64}}, {{0, 1, 0}, {0, 64, 0}, {0, 4, 8}, {0, 2, 32}, {0, 1, 2}, {0, 16, 32}}, {{0, 2, 0}, {2, 0}, {0, 1, 2}, {3, 0}, {0, 4, 8}, {4, 0}}}},
  {2, {{{0, 4, 0}, {0, 32, 0}, {0, 1, 8}, {0, 1, 16}, {0, 4, 2}, {0, 16, 64}}, {{0, 8, 0}, {0, 16, 0}, {0, 4, 2}, {0, 4, 64}, {0, 1, 8}, {0, 64, 32}}, {{0, 1, 0}, {0, 64, 0}, {0, 2, 8}, {0, 8, 32}, {0, 1, 4}, {0, 16, 32}}, {{0, 2, 0}, {2, 0}, {0, 1, 4}, {3, 0}, {0, 2, 8}, {4, 0}}}},
  {2, {{{0, 2, 0}, {0, 16, 0}, {0, 1, 8}, {0, 4, 32}, {0, 4, 2}, {0, 64, 16}}, {{0, 1, 0}, {0, 64, 0}, {0, 4, 2}, {0, 8, 16}, {0, 1, 8}, {0, 16, 32}}, {{0, 8, 0}, {0, 32, 0}, {0, 1, 4}, {0, 1, 64}, {0, 2, 8}, {0, 64, 32}}, {{0, 4, 0}, {2, 0}, {0, 2, 8}, {3, 0}, {0, 1, 4}, {4, 0}}}},
  {3, {{{0, 4, 0}, {0, 16, 0}, {0, 2, 8}, {0, 1, 16}, {0, 1, 4}, {0, 64, 32}}, {{0, 8, 0}, {0, 32, 0}, {0, 1, 4}, {0, 2, 64}, {0, 2, 8}, {0, 16, 32}}, {{0, 2, 0}, {0, 64, 0}, {0, 1, 8}, {0, 4, 32}, {0, 4, 2}, {0, 64, 16}}, {{0, 1, 0}, {2, 0}, {0, 4, 2}, {3, 0}, {0, 1, 8}, {4, 0}}}},
  {3, {{{0, 8, 0}, {0, 16, 0}, {0, 1, 2}, {0, 1, 32}, {0, 8, 4}, {0, 64, 32}}, {{0, 2, 0}, {0, 32, 0}, {0, 8, 4}, {0, 2, 64}, {0, 1, 2}, {0, 16, 64}}, {{0, 4, 0}, {0, 64, 0}, {0, 2, 4}, {0, 4, 16}, {0, 1, 8}, {0, 16, 32}}, {{0, 1, 0}, {2, 0}, {0, 1, 8}, {3, 0}, {0, 2, 4}, {4, 0}}}},
};
