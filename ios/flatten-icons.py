"""Flatten the app icons in a staged .app bundle onto the opaque
near-black navy background (8, 11, 20), compositing partial alpha.

App Store validation rejects icons with an alpha channel; the
upstream Wesnoth icon has transparency. Pure stdlib PNG codec.
Used by ios/package-store-ipa.sh; copied from the one-off fix script
that produced the accepted TestFlight build (fix6, 22 Dec 2026).
"""
import struct, sys, zlib
BG = (8, 11, 20)  # near-black navy: matches the emblem silhouette outline

def read_png(path):
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8; idat = b""; w = h = None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos+8])
        chunk = data[pos+8:pos+8+ln]
        if typ == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", chunk[:10])
            assert bd == 8 and ct == 6, (path, bd, ct)
        elif typ == b"IDAT":
            idat += chunk
        pos += 12 + ln
    raw = zlib.decompress(idat)
    bpp = 4; stride = w * bpp
    rows = []; prev = bytearray(stride); off = 0
    for y in range(h):
        f = raw[off]; line = bytearray(raw[off+1:off+1+stride]); off += 1 + stride
        for i in range(stride):
            a = line[i-bpp] if i >= bpp else 0
            b = prev[i]; c = prev[i-bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 0xFF
            elif f == 2: line[i] = (line[i] + b) & 0xFF
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 0xFF
            elif f == 4:
                p = a + b - c; pa, pb, pc = abs(p-a), abs(p-b), abs(p-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        rows.append(line); prev = line
    return w, h, rows

def write_rgb_png(path, w, h, rgb_rows):
    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        return c + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(r) for r in rgb_rows)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + \
          chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    open(path, "wb").write(out)

app = sys.argv[1]
for name in ["AppIcon1024.png", "AppIcon60x60@2x.png",
             "AppIcon76x76@2x.png", "AppIcon83.5x83.5@2x.png"]:
    p = app + "/" + name
    w, h, rows = read_png(p)
    out_rows = []
    br, bg_, bb = BG
    for line in rows:
        out = bytearray(w * 3)
        j = 0
        for x in range(0, w * 4, 4):
            a = line[x+3]
            if a == 255:
                out[j] = line[x]; out[j+1] = line[x+1]; out[j+2] = line[x+2]
            elif a == 0:
                out[j] = br; out[j+1] = bg_; out[j+2] = bb
            else:
                ia = 255 - a
                out[j]   = (line[x]   * a + br * ia) // 255
                out[j+1] = (line[x+1] * a + bg_ * ia) // 255
                out[j+2] = (line[x+2] * a + bb * ia) // 255
            j += 3
        out_rows.append(out)
    write_rgb_png(p, w, h, out_rows)
    print("flattened", name, w, h)
print("icons done")
