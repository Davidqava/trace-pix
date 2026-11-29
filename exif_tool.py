#!/usr/bin/env python3
"""EXIF Metadata Extractor & Stripper.

Baca metadata tersembunyi dari foto (kamera, waktu, GPS) dan hapus
bersih sebelum foto di-upload ke internet.
"""
from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from PIL import ExifTags, Image, ImageOps
from PIL.TiffImagePlugin import IFDRational

EXIF_IFD = 0x8769
GPS_IFD = 0x8825
SUPPORTED = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def _clean(value):
    """Ubah nilai EXIF (bytes, rasional, tuple) jadi tipe yang aman dicetak/JSON."""
    if isinstance(value, bytes):
        return value.decode(errors="replace").strip("\x00")
    if isinstance(value, IFDRational):
        return float(value)
    if isinstance(value, (tuple, list)):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    return value


def _to_degrees(dms) -> float:
    d, m, s = (float(x) for x in dms)
    return d + m / 60 + s / 3600


def parse_gps(gps_ifd) -> dict | None:
    """Ubah GPS IFD jadi koordinat desimal + link Google Maps."""
    named = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
    try:
        lat = _to_degrees(named["GPSLatitude"])
        lon = _to_degrees(named["GPSLongitude"])
    except (KeyError, TypeError, ValueError):
        return None
    if named.get("GPSLatitudeRef") == "S":
        lat = -lat
    if named.get("GPSLongitudeRef") == "W":
        lon = -lon
    result = {
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "maps_url": f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}",
    }
    if "GPSAltitude" in named:
        result["altitude_m"] = round(float(named["GPSAltitude"]), 1)
    return result


def read_metadata(path: Path) -> dict:
    """Baca semua EXIF dari satu file gambar."""
    with Image.open(path) as img:
        exif = img.getexif()
        tags = {ExifTags.TAGS.get(k, k): _clean(v) for k, v in exif.items()}
        for k, v in exif.get_ifd(EXIF_IFD).items():
            tags[ExifTags.TAGS.get(k, k)] = _clean(v)
        gps = parse_gps(exif.get_ifd(GPS_IFD)) if exif.get_ifd(GPS_IFD) else None
        tags.pop("GPSInfo", None)
        return {
            "file": str(path),
            "format": img.format,
            "size": list(img.size),
            "exif": tags,
            "gps": gps,
        }


def strip_metadata(src: Path, dst: Path) -> None:
    """Simpan salinan gambar tanpa metadata (EXIF, XMP, teks PNG, dll)."""
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)  # pertahankan orientasi sebelum tag dibuang
        if img.mode == "P":
            img = img.convert("RGBA" if "transparency" in img.info else "RGB")
        clean = Image.frombytes(img.mode, img.size, img.tobytes())
        fmt = Image.open(src).format
        kwargs = {"quality": 95} if fmt == "JPEG" else {}
        clean.save(dst, format=fmt, **kwargs)

PLATFORM_WIDTHS = {236, 474, 564, 736, 1080, 1200, 1600}  # ukuran umum hasil kompresi platform

SEARCH_SITES = {
    "Google Lens": "https://lens.google.com/",
    "TinEye": "https://tineye.com/",
    "Yandex Images": "https://yandex.com/images/",
}


def average_hash(path: Path, hash_size: int = 8) -> str:
    """Sidik jari gambar: foto yang sama/mirip menghasilkan hash yang mirip."""
    with Image.open(path) as img:
        small = img.convert("L").resize(
            (hash_size, hash_size), Image.Resampling.LANCZOS
        )
    pixels = list(small.getdata())
    avg = sum(pixels) / len(pixels)
    bits = "".join("1" if p > avg else "0" for p in pixels)
    return f"{int(bits, 2):0{hash_size * hash_size // 4}x}"


def analyze(path: Path) -> dict:
    """Cek apakah metadata hilang dan beri petunjuk langkah berikutnya."""
    meta = read_metadata(path)
    hints = []
    if not meta["exif"]:
        hints.append("EXIF kosong: kemungkinan sudah dibersihkan platform atau edit.")
        if max(meta["size"]) in PLATFORM_WIDTHS:
            hints.append(
                f"Sisi terpanjang {max(meta['size'])}px termasuk ukuran umum hasil "
                "kompresi platform (perkiraan, bukan bukti)."
            )
        hints.append("Coba reverse image search untuk menemukan sumber aslinya.")
        hints.append("Cari petunjuk visual: papan nama, arsitektur, plat, landmark.")
    elif meta["gps"] is None:
        hints.append("EXIF ada tetapi tanpa GPS. Cek waktu dan model kamera sebagai konteks.")
    return {
        "file": str(path),
        "has_exif": bool(meta["exif"]),
        "has_gps": meta["gps"] is not None,
        "hash": average_hash(path),
        "hints": hints,
    }
    
def locate(path: Path, top_k: int = 5) -> dict:
    """Cari lokasi: pakai EXIF GPS kalau ada, kalau tidak tebak dengan GeoCLIP."""
    meta = read_metadata(path)
    if meta["gps"]:
        return {"source": "exif", "results": [meta["gps"]]}

    try:
        from geoclip import GeoCLIP
    except ImportError:
        raise SystemExit("Fitur ini butuh: pip install geoclip")

    model = GeoCLIP().eval()
    coords, scores = model.predict(str(path), top_k=top_k)
    results = []
    for (lat, lon), score in zip(coords, scores):
        lat, lon = float(lat), float(lon)
        results.append({
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "score": round(float(score), 4),
            "maps_url": f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}",
        })
    return {"source": "geoclip", "results": results}

def iter_images(target: Path):
    if target.is_file():
        yield target
    else:
        for p in sorted(target.rglob("*")):
            if p.suffix.lower() in SUPPORTED:
                yield p


def print_report(meta: dict) -> None:
    print(f"\n=== {meta['file']} ({meta['format']}, {meta['size'][0]}x{meta['size'][1]}) ===")
    keys = ["Make", "Model", "Software", "DateTime", "DateTimeOriginal", "LensModel"]
    shown = False
    for k in keys:
        if k in meta["exif"]:
            print(f"  {k:<18}: {meta['exif'][k]}")
            shown = True
    other = len(meta["exif"]) - sum(k in meta["exif"] for k in keys)
    if not meta["exif"]:
        print("  (tidak ada metadata EXIF)")
    elif other:
        print(f"  + {other} tag lain (pakai --json untuk lihat semua)")
    if meta["gps"]:
        g = meta["gps"]
        print(f"  [!] GPS DITEMUKAN : {g['latitude']}, {g['longitude']}")
        print(f"      Peta          : {g['maps_url']}")
    elif shown or meta["exif"]:
        print("  GPS               : tidak ada")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="EXIF Metadata Extractor & Stripper")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("read", help="tampilkan metadata")
    r.add_argument("path", type=Path, help="file atau folder")
    r.add_argument("--json", action="store_true", help="output JSON lengkap")

    s = sub.add_parser("strip", help="hapus metadata")
    s.add_argument("path", type=Path, help="file atau folder")
    s.add_argument("-o", "--output", type=Path, help="folder output (default: <nama>_clean)")
    s.add_argument("--in-place", action="store_true", help="timpa file asli (hati-hati)")
    a = sub.add_parser("analyze", help="deteksi metadata hilang + petunjuk lanjutan")
    a.add_argument("path", type=Path, help="file atau folder")
    a.add_argument("--open", action="store_true", help="buka situs reverse image search")
    l = sub.add_parser("locate", help="cari lokasi foto (EXIF, atau tebakan AI)")
    l.add_argument("path", type=Path, help="file atau folder")
    l.add_argument("--top", type=int, default=5, help="jumlah tebakan teratas")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if not args.path.exists():
        print(f"Error: '{args.path}' tidak ditemukan", file=sys.stderr)
        return 1
    files = list(iter_images(args.path))
    if not files:
        print("Tidak ada gambar yang didukung.", file=sys.stderr)
        return 1

    if args.cmd == "read":
        results = []
        for f in files:
            try:
                results.append(read_metadata(f))
            except OSError as e:
                print(f"Lewati {f}: {e}", file=sys.stderr)
        if args.json:
            print(json.dumps(results, indent=2, ensure_ascii=False, default=str))
        else:
            for m in results:
                print_report(m)
        return 0
    
    if args.cmd == "analyze":
        for f in files:
            r = analyze(f)
            print(f"\n=== {r['file']} ===")
            print(f"  EXIF: {'ada' if r['has_exif'] else 'TIDAK ADA'} | "
                  f"GPS: {'ada' if r['has_gps'] else 'tidak ada'}")
            print(f"  Hash: {r['hash']}")
            for h in r["hints"]:
                print(f"  - {h}")
        if args.open:
            for name, url in SEARCH_SITES.items():
                print(f"Membuka {name}...")
                webbrowser.open(url)
        return 0
    
    if args.cmd == "locate":
        for f in files:
            r = locate(f, args.top)
            print(f"\n=== {f} ===")
            if r["source"] == "exif":
                g = r["results"][0]
                print("  Sumber : EXIF GPS (akurat)")
                print(f"  Lokasi : {g['latitude']}, {g['longitude']}")
                print(f"  Peta   : {g['maps_url']}")
            else:
                print("  Sumber : tebakan AI GeoCLIP (PERKIRAAN, bukan fakta)")
                for i, g in enumerate(r["results"], 1):
                    print(f"  {i}. {g['latitude']}, {g['longitude']}  (skor {g['score']})")
                    print(f"     {g['maps_url']}")
        return 0

    for f in files:
        if args.in_place:
            dst = f
        elif args.path.is_dir():
            root = args.output or Path(f"{args.path}_clean")
            dst = root / f.relative_to(args.path)
        elif args.output:
            dst = args.output / f.name
        else:
            dst = f.with_name(f"{f.stem}_clean{f.suffix}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        strip_metadata(f, dst)
        print(f"Bersih: {f} -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
