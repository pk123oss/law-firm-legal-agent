"""Numerical checks plus a full reference pass when the local weights exist."""
import json
import unittest
from threading import Event
from unittest.mock import Mock, patch

import numpy as np

from app.config import ROOT_DIR
from app.routers.model import _calculate, _inspection_lock
from app.services.forward_pass import MODEL, TOKENIZER, attention, decoder, distribution, forward, rms, rotate
from app.services.gguf_weights import _HALF, _q4, _q6


class ForwardTests(unittest.TestCase):
    def test_q4_packed_scales_and_offsets(self):
        # Encode eight independently chosen scales, offsets and groups of 32.
        s = np.array([1, 32, 17, 42, 51, 25, 38, 2], dtype=np.uint8)
        m = np.array([0, 2, 15, 16, 33, 48, 22, 63], dtype=np.uint8)
        x = np.random.default_rng(4).integers(0, 16, size=(8, 32), dtype=np.uint8)
        b = np.zeros((1, 144), dtype=np.uint8)
        b[0, :4] = np.array([0.5, 0.25], dtype="<f2").view(np.uint8)
        b[0, 4:8] = s[:4] | ((s[4:] >> 4) << 6)
        b[0, 8:12] = m[:4] | ((m[4:] >> 4) << 6)
        b[0, 12:16] = (s[4:] & 15) | (m[4:] << 4)
        b[0, 16:] = (x[::2] | (x[1::2] << 4)).ravel()
        y = np.empty((1, 256), dtype=np.float32)
        _q4(b, y, _HALF)
        np.testing.assert_array_equal(y.reshape(8,32), 0.5 * x * s[:,None] - 0.25 * m[:,None])

    def test_q6_signed_values(self):
        x = np.random.default_rng(6).integers(0, 64, size=(2,4,32), dtype=np.uint8)
        scales = np.arange(-8,8,dtype=np.int8)
        b = np.zeros((1, 210), dtype=np.uint8)
        b[0, :128] = ((x[:,:2] & 15) | (x[:,2:] << 4)).ravel()
        for bit in range(4):
            b[0, 128:192] |= ((x[:,bit] >> 4) << (2*bit)).ravel()
        b[0, 192:208] = scales.view(np.uint8)
        b[0, 208:] = np.array([0.125], dtype="<f2").view(np.uint8)
        y = np.empty((1, 256), dtype=np.float32)
        _q6(b, y, _HALF)
        np.testing.assert_array_equal(y.reshape(16,16), (x.reshape(16,16) - 32.) * scales[:,None] / 8.)

    def test_causal_attention_and_groups(self):
        rng = np.random.default_rng(2)
        q = rng.normal(size=(4,4,8)).astype(np.float32)
        k, v = rng.normal(size=(2,4,2,8)).astype(np.float32)
        out, p = attention(q,k,v,1000000.)
        np.testing.assert_allclose(p.sum(-1), 1, atol=1e-6)
        self.assertEqual(np.triu(p, k=1).sum(), 0)
        np.testing.assert_allclose(out[0].reshape(4,8), np.repeat(v[0], 2, axis=0))
        prefix, _ = attention(q[:3],k[:3],v[:3],1000000.)
        np.testing.assert_allclose(out[:3], prefix, atol=1e-6)
        np.testing.assert_array_equal(rotate(np.array([1, 2, 3, 4]), 0, 1), [-3,-4,1,2])

    def test_probabilities_use_full_vocabulary(self):
        data = distribution(np.zeros(16), Mock(decode=lambda *a, **kw: "词"))
        for score in data["scores"]:
            self.assertEqual(len(score["probabilities"]), 8)
            self.assertEqual(sum(score["probabilities"]), .5)
            self.assertEqual(score["entropy"], 4.)

    def test_layer_measures_follow_the_residual_path(self):
        # Identity projections with no bias and one position. Attention has
        # exactly one visible key, so the context must equal its value.
        weights = Mock(meta={"qwen2.attention.layer_norm_rms_epsilon": 1e-6,
                             "qwen2.rope.freq_base": 1e6})
        weights.project.side_effect = lambda name, x: x
        weights.vector.side_effect = lambda name: 0 if name.endswith("bias") else 1
        x = np.linspace(-3, 4, 256, dtype=np.float32)[None]
        out, _, stats = decoder(weights, 0, x)
        norm = lambda a: a / np.sqrt(np.mean(a*a) + 1e-6)
        y = norm(x)
        residual = x + y
        z = norm(residual)
        gated = z**2 / (1. + np.exp(-z))
        for name in ("q", "k", "v"):
            np.testing.assert_allclose(stats[name], rms(y.reshape(1, 2, 128)))
        for name, value in {"attnNorm": y, "attn": y, "residual": residual, "ffnNorm": z,
                            "gate": z, "up": z, "gated": gated, "ffn": gated}.items():
            np.testing.assert_allclose(stats[name], rms(value), rtol=1e-6)
        np.testing.assert_allclose(out, residual + gated, atol=1e-6)

    def test_experiment_busy_and_stop(self):
        send = Mock()
        stop = Event()
        with _inspection_lock:
            _calculate("测试", send, stop)
        self.assertEqual(send.call_args[0][0]["type"], "error")
        send.reset_mock()
        stop.set()
        with patch("app.services.forward_pass.forward", return_value=iter([{"type":"tokens"}])):
            _calculate("测试", send, stop)
        self.assertFalse(_inspection_lock.locked())
        send.assert_not_called()

    @unittest.skipUnless(MODEL.is_file() and TOKENIZER.is_file(), "v4 weights not present")
    def test_gguf_matches_recorded_example(self):
        record = json.loads((ROOT_DIR / "frontend/src/model/forward-example.json").read_text("utf-8"))
        events = list(forward(record["text"]))
        self.assertEqual(events[0], record["events"][0])
        self.assertEqual(len(events), 31)
        for i, event in enumerate(events[2:-1], start=1):
            self.assertEqual(event["index"], i)
            np.testing.assert_allclose(event["rms"], record["events"][i+1]["rms"], rtol=2e-3, atol=1e-5)
            for name, heads in (("q", 28), ("k", 4), ("v", 4)):
                self.assertEqual(np.shape(event[name]), (8, heads))
                np.testing.assert_allclose(event[name], record["events"][i+1][name], rtol=2e-3, atol=1e-5)
            for row in range(8):
                start = row*(row+1)//2
                p = np.array(event["causal"])[:,start:start+row+1]
                np.testing.assert_allclose(p.sum(1), 1., atol=5e-6)
        self.assertEqual(events[-1]["candidates"][0]["text"], "生效")
        self.assertEqual(events[-1]["vocab"], 152064)
        self.assertGreater(events[-1]["scores"][-1]["entropy"], events[-1]["scores"][0]["entropy"])
