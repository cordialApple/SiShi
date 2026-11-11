# Visual Similarity Baselines

## Image Contract

Visual functions consume a two-dimensional floating-point array. Values range from zero to one, where zero is background and one is glyph ink. Rendering and geometric normalization remain separate concerns.

## Gaussian Noise

Additive Gaussian noise is an augmentation and corruption probe. It can make later models less dependent on exact raster values, but it does not model human proxy choice and cannot replace proxy-match labels.

Use mild random strengths during training. Keep the primary evaluation clean and report corrupted evaluation separately by fixed severity and seed. Font changes, blur, affine displacement, stroke-width changes, and compression are distinct corruptions and should receive separate controls.

## Fourier Features

The low-frequency magnitude descriptor is compact and tolerant of translation. It is suitable for candidate generation and ablation tests. Magnitude alone loses phase information, so it cannot establish that two glyph regions have the same spatial arrangement.

FFT cross-correlation keeps relative Fourier phase and searches over translation. It is suitable as a second baseline score after images have the same canvas size. It remains sensitive to font, scale, stroke width, and rotation.

Neither Fourier score replaces exact component, directional, or structural evidence. Future ranking should combine independent signals and measure each with ablations.

## Priority After Rendering

1. Multi-font rendering and geometric normalization.
2. Exact pixel and FFT baselines.
3. Distance-transform or chamfer similarity.
4. HOG or edge-orientation features.
5. Learned visual embeddings after human proxy data exists.

