"""Use two valid synthetic PNGs to check immutable URLs and client cache behavior."""
import hashlib
import struct
import zlib


def png(rgb):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"\0" + bytes(rgb))) + chunk(b"IEND", b""))


objects, cache = {}, {}
catalog = {}


def publish(image):
    url = "/images/" + hashlib.sha256(image).hexdigest() + ".png"
    objects.setdefault(url, (image, "public, max-age=31536000, immutable"))
    catalog["image"] = url   # Change the pointer only after the new object exists.
    return url


def read(url):
    if url not in cache:
        cache[url] = objects[url]
    return cache[url]


red, blue = png((255, 0, 0)), png((0, 0, 255))
old = publish(red)
assert read(catalog["image"])[0] == red
new = publish(blue)
assert old != new and read(catalog["image"])[0] == blue
assert read(old) == (red, "public, max-age=31536000, immutable")
assert publish(blue) == new and len(objects) == 2
print("Replacement received a new URL; cached old image retained its original bytes.")
