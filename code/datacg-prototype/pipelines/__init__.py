from . import ventes, credit, segmentation, agriculture
from .common import ColonnesManquantes

ATELIERS = {
    "ventes": ventes,
    "credit": credit,
    "segmentation": segmentation,
    "agriculture": agriculture,
}

__all__ = ["ATELIERS", "ColonnesManquantes"]
