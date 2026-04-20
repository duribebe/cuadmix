"""cuadmix — GPU-accelerated classical ADMIXTURE."""

__version__ = "0.1.0a0"

from .model import Admix, AdmixConfig
from .io import read_bed, read_pop

__all__ = ["Admix", "AdmixConfig", "read_bed", "read_pop", "__version__"]
