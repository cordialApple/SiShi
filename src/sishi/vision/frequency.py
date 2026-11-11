import numpy as np
from numpy.typing import ArrayLike, NDArray

from sishi.vision._images import requireInk, toUnitImage


def extractFftMagnitudeFeatures(
    image: ArrayLike,
    *,
    frequencySize: int = 9,
) -> NDArray[np.float32]:
    unitImage = toUnitImage(image)
    requireInk(unitImage)
    validateFrequencySize(frequencySize, unitImage.shape)

    spectrum = np.fft.fftshift(np.fft.fft2(unitImage, norm="ortho"))
    rowCenter, columnCenter = (dimension // 2 for dimension in unitImage.shape)
    radius = frequencySize // 2
    lowFrequencySpectrum = spectrum[
        rowCenter - radius : rowCenter + radius + 1,
        columnCenter - radius : columnCenter + radius + 1,
    ]
    features = np.log1p(np.abs(lowFrequencySpectrum)).ravel()
    featureNorm = float(np.linalg.norm(features))
    return (features / featureNorm).astype(np.float32, copy=False)


def computeFftCrossCorrelationSimilarity(
    leftImage: ArrayLike,
    rightImage: ArrayLike,
) -> float:
    leftUnitImage = toUnitImage(leftImage)
    rightUnitImage = toUnitImage(rightImage)
    if leftUnitImage.shape != rightUnitImage.shape:
        raise ValueError("images must have matching shape")
    requireInk(leftUnitImage)
    requireInk(rightUnitImage)

    fullShape = tuple(2 * dimension - 1 for dimension in leftUnitImage.shape)
    leftSpectrum = np.fft.rfft2(leftUnitImage, s=fullShape, axes=(-2, -1))
    rightSpectrum = np.fft.rfft2(rightUnitImage, s=fullShape, axes=(-2, -1))
    crossCorrelation = np.fft.irfft2(
        leftSpectrum * np.conjugate(rightSpectrum),
        s=fullShape,
        axes=(-2, -1),
    )
    normalization = float(np.linalg.norm(leftUnitImage) * np.linalg.norm(rightUnitImage))
    similarity = float(np.max(crossCorrelation)) / normalization
    return float(np.clip(similarity, 0.0, 1.0))


def validateFrequencySize(frequencySize: int, imageShape: tuple[int, ...]) -> None:
    if frequencySize <= 0 or frequencySize % 2 == 0 or frequencySize > min(imageShape):
        raise ValueError("frequencySize must be positive, odd, and fit within the image")
