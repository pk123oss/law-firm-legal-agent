"""Directory reader for the project's GGUF v3 file. Does not load model tensors."""
import struct

DTYPES = {0: "F32", 12: "Q4_K", 14: "Q6_K"}


def read_directory(file):
    def number(fmt):
        return struct.unpack("<" + fmt, file.read(struct.calcsize("<" + fmt)))[0]

    def string():
        return file.read(number("Q")).decode()

    def value(kind):
        if kind == 8:
            return string()
        if kind == 9:
            # Skip tokenizer arrays without loading the vocabulary.
            item, count = number("I"), number("Q")
            for _ in range(count):
                if item == 8:
                    file.seek(number("Q"), 1)
                else:
                    value(item)
            return count
        return number("B b H h I i f ? - - Q q d".split()[kind])

    if file.read(4) != b"GGUF" or number("I") != 3:
        raise ValueError("Expected GGUF v3")
    count, fields = number("Q"), number("Q")
    meta = {}
    for _ in range(fields):
        name = string()
        meta[name] = value(number("I"))
    tensors = {}
    for _ in range(count):
        name = string()
        shape = [number("Q") for _ in range(number("I"))]
        while len(shape) > 1 and shape[-1] == 1:
            shape.pop()
        tensors[name] = shape, DTYPES[number("I")], number("Q")
    alignment = meta.get("general.alignment", 32)
    start = (file.tell() + alignment - 1) // alignment * alignment
    return meta, tensors, start
