"""Bots with a taste. Each is the Hard bot with some of its priorities raised, so a table can tell them apart."""

CHARACTERS = {
    # Arms early and keeps ahead of both neighbors.
    'warlord': dict(front=2.6, front_discount=0.9, shield=0.5, science=0.75, science_potential=0.5),
    # Earns and saves coins, and buys instead of producing.
    'merchant': dict(coin=0.6, trade=1.6, coin_hoard=24.0, coin_hoard_factor=0.9, front=0.5, production=0.5),
    # Collects science from the first turn on.
    'scholar': dict(science=1.5, science_potential=3.0, science_rules=0.0, front=0.5),
}
