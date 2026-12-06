"use strict";

(() => {
  const MAX_CLUES = 4;
  const MAX_K = 50;
  const DEFAULT_K = 10;
  const nativeFetch = window.fetch.bind(window);

  async function loadAsset(path, kind) {
    const response = await nativeFetch(path);
    if (!response.ok) {
      throw new Error(`missing ${path}`);
    }
    return response[kind]();
  }

  async function loadModel() {
    const [meta, weights, candidates, examples, glyphText, features, vectors] = await Promise.all([
      loadAsset("model/meta.json", "json"),
      loadAsset("model/weights.json", "json"),
      loadAsset("model/candidates.json", "json"),
      loadAsset("model/examples.json", "json"),
      loadAsset("model/glyphs.txt", "text"),
      loadAsset("model/features.f32", "arrayBuffer"),
      loadAsset("model/candidates.f32", "arrayBuffer"),
    ]);
    const glyphIndex = new Map(Array.from(glyphText, (glyph, index) => [glyph, index]));
    return {
      meta,
      weights,
      candidates,
      examples,
      glyphIndex,
      features: new Float32Array(features),
      vectors: new Float32Array(vectors),
    };
  }

  function affine(weight, bias, input) {
    return weight.map((row, i) => row.reduce((sum, w, j) => sum + w * input[j], bias[i]));
  }

  function encodeQuery(model, clues) {
    const { weights, features, meta, glyphIndex } = model;
    const dim = meta.feature_dim;
    const query = new Float64Array(meta.embedding_dim);
    for (const { glyph, position } of clues) {
      const offset = glyphIndex.get(glyph) * dim;
      const direction = weights.direction[weights.directions.indexOf(position)];
      const input = [...features.subarray(offset, offset + dim), ...direction];
      const hidden = affine(weights.w1, weights.b1, input).map((value) => Math.max(0, value));
      affine(weights.w2, weights.b2, hidden).forEach((value, i) => {
        query[i] += value / clues.length;
      });
    }
    const norm = Math.max(Math.hypot(...query), 1e-12);
    return query.map((value) => value / norm);
  }

  function validate(model, body) {
    const clues = body?.clues;
    if (!Array.isArray(clues) || clues.length < 1 || clues.length > MAX_CLUES) {
      return `clues: provide 1 to ${MAX_CLUES} clues`;
    }
    const k = body.k ?? DEFAULT_K;
    if (!Number.isInteger(k) || k < 1 || k > MAX_K) {
      return `k: must be between 1 and ${MAX_K}`;
    }
    for (const { glyph, position } of clues) {
      if (typeof glyph !== "string" || Array.from(glyph).length !== 1) {
        return "glyph must be exactly one character";
      }
      if (!model.weights.directions.includes(position)) {
        return `position must be one of ${model.weights.directions.join(", ")}`;
      }
      if (!model.glyphIndex.has(glyph)) {
        return `Cannot render '${glyph}' in the model font`;
      }
    }
    return null;
  }

  function search(model, body) {
    const start = performance.now();
    const problem = validate(model, body);
    if (problem) {
      return [422, { detail: problem }];
    }
    const query = encodeQuery(model, body.clues);
    const dim = model.meta.embedding_dim;
    const scores = model.candidates.map((_, row) => {
      let score = 0;
      for (let i = 0; i < dim; i += 1) {
        score += model.vectors[row * dim + i] * query[i];
      }
      return score;
    });
    const order = scores
      .map((_, index) => index)
      .sort((a, b) => scores[b] - scores[a])
      .slice(0, body.k ?? DEFAULT_K);
    const results = order.map((index, position) => {
      const { char, pinyin, definition, decomposition } = model.candidates[index];
      return {
        rank: position + 1,
        char,
        score: Math.round(scores[index] * 1e4) / 1e4,
        pinyin,
        definition,
        decomposition,
      };
    });
    return [
      200,
      {
        results,
        candidate_count: model.candidates.length,
        latency_ms: Math.round((performance.now() - start) * 100) / 100,
      },
    ];
  }

  const ready = loadModel();
  window.sishiReady = ready;

  async function route(path, init) {
    const model = await ready;
    if (path === "/api/health") {
      return [200, { status: "ok", model: model.meta.model, candidates: model.candidates.length }];
    }
    if (path === "/api/examples") {
      return [200, model.examples];
    }
    if (path === "/api/search" && init?.method === "POST") {
      return search(model, JSON.parse(init.body));
    }
    return [404, { detail: "Not Found" }];
  }

  // app.js is shared verbatim with the FastAPI build, so serve its /api calls in-page.
  window.fetch = async (input, init) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) {
      return nativeFetch(input, init);
    }
    const [status, payload] = await route(url.pathname, init);
    return new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  };
})();
