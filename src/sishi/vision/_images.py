import numpy as np
from numpy.typing import ArrayLike, NDArray

type UnitImage = NDArray[np.float32]


def toUnitImage(image: ArrayLike) -> UnitImage:
    unitImage: UnitImage = np.asarray(image, dtype=np.float32)
    if unitImage.ndim != 2 or unitImage.size == 0:
        raise ValueError("image must be a non-empty two-dimensional array")
    if not np.all(np.isfinite(unitImage)):
        raise ValueError("image values must be finite")
    if np.any(unitImage < 0.0) or np.any(unitImage > 1.0):
        raise ValueError("image values must be within [0, 1]")
    return unitImage


def requireInk(image: UnitImage) -> None:
    if not np.any(image > 0.0):
        raise ValueError("image must contain nonzero glyph ink")
