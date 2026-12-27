"""Bounded, row-wise Q4_K / Q6_K reads for the local v4 inspection pass.

The format is defined by llama.cpp's ggml-quants and gguf-py/gguf/quants.py.
Only one tile is expanded to float32, independent of the number of layers.
"""
import numpy as np
from numba import njit

from app.services.gguf_reader import read_directory

# Index the FP16 bit patterns without half-precision operations inside the JIT.
_HALF = np.arange(65536, dtype="<u2").view("<f2").astype(np.float32)
_BLOCK_BYTES = {"Q4_K": 144, "Q6_K": 210}


@njit(cache=True, nogil=True)
def _q4(blocks, dest, half):
    for i in range(len(blocks)):
        b = blocks[i]
        d = half[b[0] + 256 * b[1]]
        m = half[b[2] + 256 * b[3]]
        for j in range(4):
            # Eight 6-bit multipliers and eight 6-bit offsets share twelve bytes.
            a, c, both = b[4 + j], b[8 + j], b[12 + j]
            low_d = d * np.float32(a & 63)
            low_m = m * np.float32(c & 63)
            high_d = d * np.float32(((a >> 6) << 4) + (both & 15))
            high_m = m * np.float32(((c >> 6) << 4) + (both >> 4))
            pos = (j // 2) * 32 + 16
            shift = 4 * (j % 2)
            for k in range(32):
                dest[i, j * 32 + k] = low_d * np.float32((b[pos + k] >> shift) & 15) - low_m
                dest[i, 128 + j * 32 + k] = high_d * np.float32((b[pos + 64 + k] >> shift) & 15) - high_m


@njit(cache=True, nogil=True)
def _q6(blocks, dest, half):
    for i in range(len(blocks)):
        b = blocks[i]
        d = half[b[208] + 256 * b[209]]
        for j in range(16):
            scale = d * np.float32(np.int8(b[192 + j]))
            # Two sets of 128 values, each formed by combining four low bits and two high bits.
            lo = 64 * (j // 8) + 16 * (j % 4)
            hi = 128 + 32 * (j // 8) + 16 * (j % 2)
            for k in range(16):
                lower = (b[lo + k] >> (4 * ((j // 4) % 2))) & 15
                upper = (b[hi + k] >> (2 * ((j // 2) % 4))) & 3
                dest[i, 16 * j + k] = scale * (np.float32(lower + (upper << 4)) - np.float32(32))


class Weights:
    def __init__(self, file):
        self.file = file
        self.meta, self.tensors, self.start = read_directory(file)
        if (self.meta.get("general.architecture") != "qwen2"
                or self.meta.get("qwen2.block_count") != 28
                or self.meta.get("qwen2.embedding_length") != 3584
                or self.meta.get("qwen2.feed_forward_length") != 18944
                or self.meta.get("qwen2.attention.head_count") != 28
                or self.meta.get("qwen2.attention.head_count_kv") != 4
                or self.tensors["output.weight"][0] != [3584, 152064]):
            raise ValueError("Unexpected model dimensions")
        # 4 MiB of reusable expanded rows, plus at most 0.82 MiB of packed values.
        self.tile = np.empty((4096, 256), dtype=np.float32)

    def vector(self, name):
        (n,), dtype, offset = self.tensors[name]
        if dtype != "F32":
            raise ValueError("Expected F32 vector")
        self.file.seek(self.start + offset)
        return np.frombuffer(self.file.read(n * 4), dtype="<f4", count=n)

    def rows(self, name, index, count):
        (width, size), dtype, offset = self.tensors[name]
        blocks = width // 256
        if width % 256 or index < 0 or index + count > size or count * blocks > len(self.tile):
            raise ValueError("Invalid row range")
        stride = _BLOCK_BYTES[dtype]
        self.file.seek(self.start + offset + index * blocks * stride)
        raw = self.file.read(count * blocks * stride)
        packed = np.frombuffer(raw, dtype=np.uint8).reshape(count * blocks, stride)
        result = self.tile[:count * blocks]
        (_q4 if dtype == "Q4_K" else _q6)(packed, result, _HALF)
        return result.reshape(count, width)

    def project(self, name, x):
        (width, size), _, _ = self.tensors[name]
        step = len(self.tile) // (width // 256)
        result = np.empty((size, len(x)), dtype=np.float32)
        for start in range(0, size, step):
            stop = min(start + step, size)
            w = self.rows(name, start, stop - start)
            np.matmul(w, x.T, out=result[start:stop])
        return result.T.copy()
