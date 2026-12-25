"""What recruiting each Leader is worth, in points of the final margin over the other players.

Patrick Godau estimated these from 40,000 games in which the Leaders were drafted and recruited at random.
"""

from typing import Dict

LEADER_VALUES: Dict[str, float] = {
    'Alexander': -0.35,
    'Amytis': 2.19,
    'Archimedes': -1.56,
    'Aristotle': -2.13,
    'Bilkis': 0.82,
    'Caesar': 2.35,
    'Cleopatra': 1.55,
    'Croesus': 0.51,
    'Euclid': 0.41,
    'Hammurabi': -0.74,
    'Hannibal': 0.34,
    'Hatshepsut': 0.22,
    'Hiram': -0.7,
    'Hypatia': -1.18,
    'Imhotep': -2.2,
    'Justinian': 0.71,
    'Leonidas': -1.09,
    'Maecenas': -1.58,
    'Midas': 2.32,
    'Nebuchadnezzar': 0.12,
    'Nefertiti': 1.0,
    'Nero': -0.98,
    'Pericles': 0.33,
    'Phidias': 0.24,
    'Plato': -0.23,
    'Praxiteles': -0.61,
    'Ptolemy': 0.57,
    'Pythagoras': 0.17,
    'Ramses': 0.16,
    'Sappho': -0.4,
    'Solomon': -0.75,
    'Tomyris': -0.95,
    'Varro': 0.38,
    'Vitruvius': -0.46,
    'Xenophon': -0.84,
    'Zenobia': 0.54,
}
