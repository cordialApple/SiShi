import numpy as np
import pytest
from numpy.testing import assert_allclose

from sishi.vision import (
    computeFftCrossCorrelationSimilarity,
    extractFftMagnitudeFeatures,
)


def createVerticalStroke() -> np.ndarray:
    image = np.zeros((16, 16), dtype=np.float32)
    image[4:12, 7] = 1.0
    return image


def test_extractFftMagnitudeFeatures_returns_normalized_vector() -> None:
    features = extractFftMagnitudeFeatures(createVerticalStroke(), frequencySize=9)

    assert features.shape == (81,)
    assert features.dtype == np.float32
    assert np.linalg.norm(features) == pytest.approx(1.0)


def test_extractFftMagnitudeFeatures_ignores_circular_translation() -> None:
    image = createVerticalStroke()
    shiftedImage = np.roll(image, shift=(3, -2), axis=(0, 1))

    features = extractFftMagnitudeFeatures(image, frequencySize=9)
    shiftedFeatures = extractFftMagnitudeFeatures(shiftedImage, frequencySize=9)

    assert_allclose(features, shiftedFeatures, atol=1e-6)


def test_computeFftCrossCorrelationSimilarity_tolerates_translation() -> None:
    image = createVerticalStroke()
    shiftedImage = np.roll(image, shift=(2, 3), axis=(0, 1))

    similarity = computeFftCrossCorrelationSimilarity(image, shiftedImage)

    assert similarity == pytest.approx(1.0, abs=1e-6)


def test_computeFftCrossCorrelationSimilarity_rejects_different_arrangement() -> None:
    verticalImage = createVerticalStroke()
    horizontalImage = verticalImage.T.copy()

    similarity = computeFftCrossCorrelationSimilarity(verticalImage, horizontalImage)

    assert similarity < 0.5


@pytest.mark.parametrize("frequencySize", [0, 4, 17])
def test_extractFftMagnitudeFeatures_rejects_invalid_frequency_size(
    frequencySize: int,
) -> None:
    with pytest.raises(ValueError, match="frequencySize"):
        extractFftMagnitudeFeatures(createVerticalStroke(), frequencySize=frequencySize)


def test_fourier_functions_reject_blank_images() -> None:
    blankImage = np.zeros((8, 8), dtype=np.float32)

    with pytest.raises(ValueError, match="ink"):
        extractFftMagnitudeFeatures(blankImage)
    with pytest.raises(ValueError, match="ink"):
        computeFftCrossCorrelationSimilarity(blankImage, blankImage)


def test_computeFftCrossCorrelationSimilarity_requires_matching_canvases() -> None:
    with pytest.raises(ValueError, match="shape"):
        computeFftCrossCorrelationSimilarity(
            createVerticalStroke(),
            np.ones((8, 8), dtype=np.float32),
        )
