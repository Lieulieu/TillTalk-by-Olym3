/* Mã hóa / giải mã "event stream" của Amazon Transcribe streaming qua WebSocket.
   Mỗi gói: [tổng độ dài u32][độ dài header u32][CRC prelude u32][headers][payload][CRC gói u32]. */
(function (g) {
  'use strict';
  const TABLE = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
      t[n] = c >>> 0;
    }
    return t;
  })();
  function crc32(b) {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < b.length; i++) c = TABLE[(c ^ b[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  }
  const enc = new TextEncoder();
  const dec = new TextDecoder();

  function concat(parts) {
    const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0));
    let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  }

  function encodeHeaders(headers) {
    return concat(Object.entries(headers).map(([k, v]) => {
      const kb = enc.encode(k), vb = enc.encode(v);
      const p = new Uint8Array(4 + kb.length + vb.length);
      let o = 0;
      p[o++] = kb.length; p.set(kb, o); o += kb.length;
      p[o++] = 7;                                   // kiểu chuỗi
      p[o++] = vb.length >> 8; p[o++] = vb.length & 0xFF;
      p.set(vb, o);
      return p;
    }));
  }

  function encodeMessage(headers, payload) {
    const h = encodeHeaders(headers);
    const total = 16 + h.length + payload.length;
    const m = new Uint8Array(total);
    const dv = new DataView(m.buffer);
    dv.setUint32(0, total);
    dv.setUint32(4, h.length);
    dv.setUint32(8, crc32(m.subarray(0, 8)));
    m.set(h, 12);
    m.set(payload, 12 + h.length);
    dv.setUint32(total - 4, crc32(m.subarray(0, total - 4)));
    return m;
  }

  function audioEvent(pcm) {
    return encodeMessage({ ':content-type': 'application/octet-stream', ':event-type': 'AudioEvent',
      ':message-type': 'event' }, pcm);
  }

  function decodeMessage(buf) {
    const m = new Uint8Array(buf);
    const dv = new DataView(m.buffer, m.byteOffset, m.byteLength);
    const total = dv.getUint32(0), hl = dv.getUint32(4);
    const headers = {};
    let o = 12;
    while (o < 12 + hl) {
      const nl = m[o++];
      const name = dec.decode(m.subarray(o, o + nl)); o += nl;
      if (m[o++] !== 7) break;                    // Transcribe chỉ gửi header kiểu chuỗi
      const vl = (m[o] << 8) | m[o + 1]; o += 2;
      headers[name] = dec.decode(m.subarray(o, o + vl)); o += vl;
    }
    return { headers, payload: dec.decode(m.subarray(12 + hl, total - 4)) };
  }

  // Float32 [-1, 1] -> PCM 16-bit little-endian
  function floatTo16(f) {
    const out = new Uint8Array(f.length * 2);
    const dv = new DataView(out.buffer);
    for (let i = 0; i < f.length; i++) {
      const s = Math.max(-1, Math.min(1, f[i]));
      dv.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    return out;
  }

  g.TTStt = { crc32, encodeMessage, audioEvent, decodeMessage, floatTo16 };
})(typeof window !== 'undefined' ? window : globalThis);
