import numpy as np
from numpy.typing import ArrayLike

from sishi.vision._images import UnitImage, toUnitImage


def addGaussianNoise(
    image: ArrayLike,
    standardDeviation: float,
    *,
    randomGenerator: np.random.Generator | None = None,
) -> UnitImage:
    if not np.isfinite(standardDeviation) or standardDeviation < 0.0:
        raise ValueError("standardDeviation must be finite and nonnegative")

    unitImage = toUnitImage(image)
    activeGenerator = randomGenerator or np.random.default_rng()
    noise = activeGenerator.normal(0.0, standardDeviation, unitImage.shape).astype(np.float32)
    noisyImage: UnitImage = np.clip(unitImage + noise, 0.0, 1.0).astype(
        np.float32,
        copy=False,
    )
    return noisyImage
