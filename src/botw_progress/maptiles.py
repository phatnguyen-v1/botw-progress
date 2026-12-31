"""Decode the in-game map tiles (UI/MapTex/MainField/*.sbmaptex) from your own BotW files into WebP tiles.

The map is a 12 x 10 grid of tiles of 1000 x 1000 world units (x -6000..6000, z -5000..5000), in four detail
levels: 3000, 840, 300 and 135 px (the app uses the first three, the 3000 px tiles cut into 750 px pieces).
Each .sbmaptex is Yaz0-compressed BFRES holding one BC1 (sRGB) texture in the Switch's block-linear layout.
"""

import array
import functools
import os
import struct
import sys

import texture2ddecoder

ASTC_BLOCKS = {
    0x2D: (4, 4),
    0x2E: (5, 4),
    0x2F: (5, 5),
    0x30: (6, 5),
    0x31: (6, 6),
    0x32: (8, 5),
    0x33: (8, 6),
    0x34: (8, 8),
    0x35: (10, 5),
    0x36: (10, 6),
    0x37: (10, 8),
    0x38: (10, 10),
    0x39: (12, 10),
    0x3A: (12, 12),
}


def _div_up(a, b):
    return (a + b - 1) // b


@functools.lru_cache(maxsize=4)
def _gob_runs(width_blocks, height_blocks, bpp, block_height_log2):
    """Where each 16-byte run of the linear image starts in the block-linear data, row by row.

    In a GOB (64 bytes x 8 rows, 512 bytes) each row's 64 bytes are four runs of 16 contiguous bytes, so the
    image can be copied 16 bytes at a time instead of one block at a time (all block sizes here divide 16).
    """
    block_height = 1 << block_height_log2
    gobs_wide = _div_up(width_blocks * bpp, 64)
    row_bytes = width_blocks * bpp
    x_offsets = [
        (xb // 64) * 512 * block_height + ((xb % 64) // 32) * 256 + ((xb % 32) // 16) * 32
        for xb in range(0, row_bytes, 16)
    ]
    tail = row_bytes % 16 or 16  # the last run of a row can be shorter (e.g. 75 BC1 blocks = 600 bytes)
    starts = []
    for y in range(height_blocks):
        y_base = (
            (y // (8 * block_height)) * 512 * block_height * gobs_wide
            + (y % (8 * block_height) // 8) * 512
            + ((y % 8) // 2) * 64
            + (y % 2) * 16
        )
        starts.extend(y_base + x for x in x_offsets)
    return array.array('q', starts), len(x_offsets), tail


def deswizzle(data, width_blocks, height_blocks, bpp, block_height_log2):
    """Tegra X1 block-linear -> linear, in units of compressed blocks of `bpp` bytes."""
    starts, per_row, tail = _gob_runs(width_blocks, height_blocks, bpp, block_height_log2)
    mv = memoryview(data)
    if tail == 16:
        return b''.join([mv[a : a + 16] for a in starts])
    last = per_row - 1
    return b''.join([mv[a : a + (tail if i % per_row == last else 16)] for i, a in enumerate(starts)])


# Block-compressed formats besides ASTC: kind -> (bytes per 4x4 block, decoder)
BC_FORMATS = {
    0x1A: (8, 'decode_bc1'),
    0x1C: (16, 'decode_bc3'),
    0x1D: (8, 'decode_bc4'),
    0x1E: (16, 'decode_bc5'),
    0x20: (16, 'decode_bc7'),
}


def textures(data):
    """Every texture in a BNTX file: [(name, BRTI offset)]."""
    out, i = [], data.find(b'BRTI')
    while i >= 0:
        name_at = struct.unpack_from('<Q', data, i + 0x60)[0]
        n = struct.unpack_from('<H', data, name_at)[0]
        out.append((data[name_at + 2 : name_at + 2 + n].decode('utf-8', 'replace'), i))
        i = data.find(b'BRTI', i + 4)
    return out


def decode_texture(data, i):
    """Decode the BRTI texture at offset i (first mip level) -> (width, height, BGRA bytes, kind)."""
    fmt = struct.unpack_from('<I', data, i + 0x1C)[0]
    width, height = struct.unpack_from('<II', data, i + 0x24)
    layout = struct.unpack_from('<I', data, i + 0x34)[0]
    image_size = struct.unpack_from('<I', data, i + 0x50)[0]
    ptrs = struct.unpack_from('<Q', data, i + 0x70)[0]
    mip0 = struct.unpack_from('<Q', data, ptrs)[0]
    brtd = data.find(b'BRTD')
    if brtd >= 0 and mip0 < brtd:  # not relocated (BNTX inside BFRES): relative to the BRTD data
        mip0 += brtd + 0x10
    kind = fmt >> 8
    if kind in ASTC_BLOCKS:
        bw, bh = ASTC_BLOCKS[kind]
        bpp = 16

        def decode(raw):
            return texture2ddecoder.decode_astc(raw, width, height, bw, bh)
    elif kind in BC_FORMATS:
        bw = bh = 4
        bpp, fn = BC_FORMATS[kind]

        def decode(raw):
            return getattr(texture2ddecoder, fn)(raw, width, height)
    elif kind == 0x0B:  # R8G8B8A8, uncompressed (the inventory icons, UI/StockItem/*.sbitemico)
        bw = bh = 1
        bpp = 4

        def decode(raw):
            bgra = bytearray(raw)
            bgra[0::4], bgra[2::4] = raw[2::4], raw[0::4]
            return bytes(bgra)
    else:
        raise ValueError(f'unsupported texture format 0x{fmt:04x}')
    raw = deswizzle(data[mip0 : mip0 + image_size], _div_up(width, bw), _div_up(height, bh), bpp, layout & 7)
    return width, height, decode(raw), kind


def decode_bntx(data):
    """First texture of a BNTX file -> (width, height, RGBA bytes)."""
    i = data.find(b'BRTI')
    if i < 0:
        raise ValueError('no BRTI texture')
    width, height, bgra, _ = decode_texture(data, i)
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    return width, height, bytes(rgba)


LAYERS = ('surface',)
# Bump when the tile choice or drawing changes: installs then redraw their tiles.
TILES_VERSION = 2  # 2: the 3000 px level (00), cut into pieces
# detail level folder -> file prefix: MapTex = 3000 px, MapTex1 = 840 px, MapTex2 = 300 px, MapTex3 = 135 px
LOD_PREFIX = {'00': 'MapTex', '01': 'MapTex1', '02': 'MapTex2', '03': 'MapTex3'}
COLS = 'ZABCDEFGHIJK'  # Z is the westmost column
TILE_WORLD, ORIGIN = 1000, (-6000, -5000)  # a tile's side and the map's north-west corner (x, z), in world units
LODS = ('02', '01', '00')  # the levels the app draws, the quick ones first
# Levels cut into n x n pieces: a whole 3000 px tile is 36 MB in the browser once decoded; 750 px pieces load
# only where you look. Piece (i, j) of tile (col, row) is <col * n + i>-<row * n + j>.webp.
PIECES = {'00': 4}
# The work a tile of each level takes, for the progress bar (about its pixels)
LOD_COST = {'00': 100, '01': 8, '02': 1, '03': 0.2}
# WebP effort: for the big tiles method 2 took 0.5 s instead of 1.9 s for about the same file size (a 3000 px tile)
WEBP_METHOD = {'00': 2}


def _pieces(lod, col, row):
    n = PIECES.get(lod, 1)
    return [(i, j, f'{col * n + i}-{row * n + j}.webp') for j in range(n) for i in range(n)]


def drawn(dest_dir, lod, col, row):
    """Is this tile (all its pieces) there already?"""
    return all((dest_dir / name).is_file() for _, _, name in _pieces(lod, col, row))


def draw_tile(src, dest_dir, lod, col, row):
    """Decode one .sbmaptex and save it (or its pieces) as WebP in dest_dir. Runs in a worker process."""
    from pathlib import Path

    from PIL import Image

    from . import gamefiles

    dest_dir = Path(dest_dir)
    data = gamefiles.yaz0(Path(src).read_bytes())
    at = data.find(b'BRTI')
    if at < 0:
        raise ValueError(f'no BRTI texture in {src}')
    w, h, bgra, _ = decode_texture(data, at)
    img = Image.frombytes('RGB', (w, h), bgra, 'raw', 'BGRX')  # straight to RGB: no channel swap, no alpha
    n = PIECES.get(lod, 1)
    for i, j, name in _pieces(lod, col, row):
        piece = img if n == 1 else img.crop((w * i // n, h * j // n, w * (i + 1) // n, h * (j + 1) // n))
        tmp = dest_dir / (name + '.part')
        piece.save(tmp, 'WEBP', quality=80, method=WEBP_METHOD.get(lod, 4))
        tmp.replace(dest_dir / name)
    return lod


def _workers():
    return max(1, min(os.cpu_count() or 1, 8))


def draw_tiles(todo, report, workers=None):
    """draw_tile for each of `todo` (its arguments), in parallel processes: the Yaz0 and the tile decoding are Python.
    Their folders must exist. `report` gets the fraction done and a message."""
    from pathlib import Path

    total = sum(LOD_COST[t[2]] for t in todo) or 1
    done: list[float] = [0, 0]  # cost of the tiles drawn, tiles drawn

    def finished(lod):
        done[0] += LOD_COST[lod]
        done[1] += 1
        report(done[0] / total, f'Drawing the map… {done[1]}/{len(todo)}')

    rest = todo
    if len(todo) > 1 and (workers or _workers()) > 1:
        import concurrent.futures as cf
        import multiprocessing
        from concurrent.futures.process import BrokenProcessPool

        try:
            # spawn on every system: the app runs other threads, which fork doesn't go well with
            with cf.ProcessPoolExecutor(workers or _workers(), mp_context=multiprocessing.get_context('spawn')) as pool:
                futures = {pool.submit(draw_tile, *t): t for t in todo}
                for f in cf.as_completed(futures):
                    finished(f.result())
            rest = []
        except (OSError, BrokenProcessPool) as e:  # no worker processes here: draw what's left in this one
            print(f'Map tiles: parallel drawing failed ({e}), drawing one by one', file=sys.stderr)
            rest = [t for t in todo if not drawn(Path(t[1]), *t[2:])]
    for t in rest:
        finished(draw_tile(*t))


def build_tiles(romfs, out_dir, lods=LODS, progress=None, workers=None):
    """Decode the map tiles to out_dir/surface/<lod>/<x>-<y>.webp. Returns the number of tiles.

    UI/MapTex/MainField/<prefix>_<C>-<R>.sbmaptex: column letter Z, A-K (x -6000..6000), row 0-9 (z -5000..5000).
    The file without a suffix is the fully revealed map; `_0` is the unexplored blueprint and the numbered
    ones are partly revealed versions (bit masks of tower regions). They are for towerreveal. The cheap levels are drawn
    first; tiles already there are kept.
    """
    import json
    import shutil
    import time
    from pathlib import Path

    out_dir = Path(out_dir)
    report = progress or (lambda f, m: None)
    try:
        old = json.loads((out_dir / 'meta.json').read_text(encoding='utf-8')).get('version')
    except OSError, ValueError:
        old = TILES_VERSION
    if old != TILES_VERSION:
        shutil.rmtree(out_dir, ignore_errors=True)
    todo = []
    for lod in lods:
        dest_dir = out_dir / 'surface' / lod
        dest_dir.mkdir(parents=True, exist_ok=True)
        for col in range(12):
            for row in range(10):
                src = romfs.path(f'UI/MapTex/MainField/{LOD_PREFIX[lod]}_{COLS[col]}-{row}.sbmaptex', dlc=False)
                if src and not drawn(dest_dir, lod, col, row):
                    todo.append((str(src), str(dest_dir), lod, col, row))
    draw_tiles(todo, report, workers)
    (out_dir / 'meta.json').write_text(
        json.dumps(
            {
                'version': TILES_VERSION,
                'built': int(time.time()),
                'source': 'game',
                'format': 'webp',
                'lods': list(lods),
                'pieces': {lod: PIECES.get(lod, 1) for lod in lods},
                'cols': 12,
                'rows': 10,
                'tile_world': TILE_WORLD,
                'origin': list(ORIGIN),
                'layers': list(LAYERS),
            }
        )
    )
    return len(todo)
