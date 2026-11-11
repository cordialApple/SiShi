import numpy as np
import pytest
from numpy.testing import assert_array_equal

from sishi.vision import addGaussianNoise


def test_addGaussianNoise_returns_copy_when_deviation_is_zero() -> None:
    image = np.array([[0.0, 0.5], [0.75, 1.0]], dtype=np.float32)

    noisyImage = addGaussianNoise(image, 0.0, randomGenerator=np.random.default_rng(7))

    assert_array_equal(noisyImage, image)
    assert noisyImage is not image
    assert noisyImage.dtype == np.float32


def test_addGaussianNoise_is_repeatable_with_seeded_generators() -> None:
    image = np.full((8, 8), 0.5, dtype=np.float32)

    firstImage = addGaussianNoise(image, 0.1, randomGenerator=np.random.default_rng(19))
    secondImage = addGaussianNoise(image, 0.1, randomGenerator=np.random.default_rng(19))

    assert_array_equal(firstImage, secondImage)
    assert not np.array_equal(firstImage, image)


def test_addGaussianNoise_clips_values_to_unit_range() -> None:
    image = np.array([[0.0, 1.0], [0.0, 1.0]], dtype=np.float32)

    noisyImage = addGaussianNoise(image, 100.0, randomGenerator=np.random.default_rng(3))

    assert np.all(noisyImage >= 0.0)
    assert np.all(noisyImage <= 1.0)
    assert np.any(noisyImage == 0.0)
    assert np.any(noisyImage == 1.0)


@pytest.mark.parametrize("standardDeviation", [-0.1, np.nan, np.inf])
def test_addGaussianNoise_rejects_invalid_deviation(standardDeviation: float) -> None:
    image = np.zeros((4, 4), dtype=np.float32)

    with pytest.raises(ValueError, match="standardDeviation"):
        addGaussianNoise(image, standardDeviation)


@pytest.mark.parametrize(
    "image",
    [
        np.zeros((2, 2, 1), dtype=np.float32),
        np.array([[0.0, 1.1]], dtype=np.float32),
        np.array([[0.0, np.nan]], dtype=np.float32),
    ],
)
def test_addGaussianNoise_rejects_invalid_unit_image(image: np.ndarray) -> None:
    with pytest.raises(ValueError):
        addGaussianNoise(image, 0.1)
