/* Minimal self-contained QR matrix generator (Version 3-L / 4-L Byte mode)
 * Generates standard scannable QR codes in pure JavaScript with zero external requests.
 */
(function (global) {
  const GF_EXP = new Uint8Array(512);
  const GF_LOG = new Uint8Array(256);
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];

  function gfMul(a, b) {
    return a === 0 || b === 0 ? 0 : GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGeneratorPoly(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], GF_EXP[i]);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecCount) {
    const gen = rsGeneratorPoly(ecCount);
    const res = new Uint8Array(data.length + ecCount);
    res.set(data);
    for (let i = 0; i < data.length; i++) {
      const factor = res[i];
      if (factor !== 0) {
        for (let j = 0; j < gen.length; j++) {
          res[i + j] ^= gfMul(gen[j], factor);
        }
      }
    }
    return res.slice(data.length);
  }

  // Version specs for EC Level L (single block up to version 5)
  const SPECS = [
    { ver: 1, size: 21, dataBytes: 19, ecBytes: 7, align: [] },
    { ver: 2, size: 25, dataBytes: 34, ecBytes: 10, align: [6, 18] },
    { ver: 3, size: 29, dataBytes: 55, ecBytes: 15, align: [6, 22] },
    { ver: 4, size: 33, dataBytes: 80, ecBytes: 20, align: [6, 26] },
    { ver: 5, size: 37, dataBytes: 108, ecBytes: 26, align: [6, 30] },
  ];

  function encodeData(text) {
    const bytes = new TextEncoder().encode(text);
    const spec = SPECS.find((s) => bytes.length + 2 <= s.dataBytes) || SPECS[SPECS.length - 1];
    const maxPayload = spec.dataBytes - 2;
    const payload = bytes.slice(0, maxPayload);

    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
    };

    pushBits(0b0100, 4); // Byte mode
    pushBits(payload.length, 8);
    for (const b of payload) pushBits(b, 8);
    pushBits(0, Math.min(4, spec.dataBytes * 8 - bits.length));
    while (bits.length % 8 !== 0) bits.push(0);

    const codewords = [];
    for (let i = 0; i < bits.length; i += 8) {
      let val = 0;
      for (let j = 0; j < 8; j++) val = (val << 1) | bits[i + j];
      codewords.push(val);
    }
    const padBytes = [0xec, 0x11];
    let p = 0;
    while (codewords.length < spec.dataBytes) {
      codewords.push(padBytes[p % 2]);
      p++;
    }
    const ec = rsEncode(Uint8Array.from(codewords), spec.ecBytes);
    return { spec, allBytes: [...codewords, ...ec] };
  }

  function makeMatrix(text) {
    const { spec, allBytes } = encodeData(text);
    const N = spec.size;
    const grid = Array.from({ length: N }, () => new Int8Array(N).fill(-1));
    const reserved = Array.from({ length: N }, () => new Uint8Array(N));

    const setMod = (r, c, val, isFunc) => {
      if (r < 0 || r >= N || c < 0 || c >= N) return;
      grid[r][c] = val ? 1 : 0;
      if (isFunc) reserved[r][c] = 1;
    };

    const drawFinder = (r0, c0) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const r = r0 + dr;
          const c = c0 + dc;
          if (r < 0 || r >= N || c < 0 || c >= N) continue;
          const on =
            dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6 &&
            (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
          setMod(r, c, on, true);
        }
      }
    };

    drawFinder(0, 0);
    drawFinder(0, N - 7);
    drawFinder(N - 7, 0);

    // Alignment pattern for versions >= 2
    if (spec.align.length >= 2) {
      const center = spec.align[1];
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          const on = Math.abs(dr) === 2 || Math.abs(dc) === 2 || (dr === 0 && dc === 0);
          setMod(center + dr, center + dc, on, true);
        }
      }
    }

    // Timing patterns
    for (let i = 8; i < N - 8; i++) {
      setMod(6, i, i % 2 === 0, true);
      setMod(i, 6, i % 2 === 0, true);
    }
    setMod(N - 8, 8, 1, true); // Dark module

    // Reserve format info cells
    for (let i = 0; i < 9; i++) {
      if (i !== 6) {
        reserved[8][i] = 1;
        reserved[i][8] = 1;
      }
    }
    for (let i = N - 8; i < N; i++) {
      reserved[8][i] = 1;
      reserved[i][8] = 1;
    }

    // Place data bits (mask 0: (r + c) % 2 === 0)
    const totalBits = allBytes.length * 8;
    let bitIdx = 0;
    let up = true;
    for (let col = N - 1; col > 0; col -= 2) {
      if (col === 6) col--;
      for (let i = 0; i < N; i++) {
        const r = up ? N - 1 - i : i;
        for (let dc = 0; dc < 2; dc++) {
          const c = col - dc;
          if (!reserved[r][c]) {
            let bit = 0;
            if (bitIdx < totalBits) {
              bit = (allBytes[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1;
              bitIdx++;
            }
            if ((r + c) % 2 === 0) bit ^= 1; // Mask pattern 0
            grid[r][c] = bit;
          }
        }
      }
      up = !up;
    }

    // Format info for EC Level L (01) + Mask 0 (000) -> 15-bit BCH + XOR 0x5412 = 0x77C4
    const fmt = 0x77c4;
    for (let i = 0; i <= 5; i++) {
      const bit = (fmt >> (14 - i)) & 1;
      grid[8][i] = bit;
      grid[N - 1 - i][8] = bit;
    }
    grid[8][7] = (fmt >> 8) & 1;
    grid[N - 7][8] = (fmt >> 8) & 1;
    grid[8][8] = (fmt >> 7) & 1;
    grid[8][N - 8] = (fmt >> 7) & 1;
    grid[7][8] = (fmt >> 6) & 1;
    grid[8][N - 7] = (fmt >> 6) & 1;
    for (let i = 0; i < 6; i++) {
      const bit = (fmt >> (5 - i)) & 1;
      grid[5 - i][8] = bit;
      grid[8][N - 6 + i] = bit;
    }

    return grid;
  }

  global.renderQrToCanvas = function (canvas, text, color) {
    const grid = makeMatrix(text || "https://google.com");
    const N = grid.length;
    const ctx = canvas.getContext("2d");
    const pad = 2;
    const scale = Math.floor(canvas.width / (N + pad * 2));
    const offset = Math.floor((canvas.width - scale * N) / 2);

    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = color || "#0f172a";
    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        if (grid[r][c] === 1) {
          ctx.fillRect(offset + c * scale, offset + r * scale, scale, scale);
        }
      }
    }
  };
})(window);
