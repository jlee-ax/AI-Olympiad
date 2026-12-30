"""Prepare the exact local data used by the Week 7 notebooks.

Use python prepare_week07.py --fetch after checking the original terms.
Use python prepare_week07.py --verify to verify an offline installation.
No model is loaded, no archive is extracted and no existing file is replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen, Request

FILES = json.loads(r'''[
    {
        "name": "resnet18-f37072fd.pth",
        "bytes": 46830571,
        "sha256": "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec",
        "sources": [
            "https://download.pytorch.org/models/resnet18-f37072fd.pth",
            "https://download-r2.pytorch.org/models/resnet18-f37072fd.pth"
        ]
    },
    {
        "name": "ssdlite320_mobilenet_v3_large_coco-a79551df.pth",
        "bytes": 14069355,
        "sha256": "a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2",
        "sources": [
            "https://download.pytorch.org/models/ssdlite320_mobilenet_v3_large_coco-a79551df.pth",
            "https://download-r2.pytorch.org/models/ssdlite320_mobilenet_v3_large_coco-a79551df.pth"
        ]
    },
    {
        "name": "detr/model.safetensors",
        "bytes": 166587896,
        "sha256": "830f5e2eeaada8c8c8281779dcc8ab12833972eb8514ed0a35be6c1d4420ad81",
        "sources": [
            "https://huggingface.co/facebook/detr-resnet-50/resolve/1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b/model.safetensors",
            "https://huggingface.co/facebook/detr-resnet-50/resolve/main/model.safetensors"
        ]
    },
    {
        "name": "detr/config.json",
        "bytes": 4592,
        "sha256": "e7bcf3992363f27717a863f14b193140ad2e41d4338ee012730e58a92cae17e6",
        "sources": [
            "https://huggingface.co/facebook/detr-resnet-50/resolve/1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b/config.json",
            "https://huggingface.co/facebook/detr-resnet-50/resolve/main/config.json"
        ]
    },
    {
        "name": "detr/preprocessor_config.json",
        "bytes": 290,
        "sha256": "0673fea2a6d3cf92cdbab3c7426c0ecdf8a4729a2a4d5199033dcd66a2b8759b",
        "sources": [
            "https://huggingface.co/facebook/detr-resnet-50/resolve/1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b/preprocessor_config.json",
            "https://huggingface.co/facebook/detr-resnet-50/resolve/main/preprocessor_config.json"
        ]
    },
    {
        "name": "vit/model.safetensors",
        "bytes": 22883348,
        "sha256": "fecf81b492bd13ee7a5297cb74d1d417aac8bf7e1b7d96aed89c4691984587ed",
        "sources": [
            "https://huggingface.co/timm/vit_tiny_patch16_224.augreg_in21k_ft_in1k/resolve/7d3afdd0cf93ad84d986eb2d6bcc5812ebd0b106/model.safetensors",
            "https://huggingface.co/timm/vit_tiny_patch16_224.augreg_in21k_ft_in1k/resolve/main/model.safetensors"
        ]
    },
    {
        "name": "vit/config.json",
        "bytes": 586,
        "sha256": "e328e0f3717427f87898184cd8eba835526a8deaaba703b5066b307afea10e80",
        "sources": [
            "https://huggingface.co/timm/vit_tiny_patch16_224.augreg_in21k_ft_in1k/resolve/7d3afdd0cf93ad84d986eb2d6bcc5812ebd0b106/config.json",
            "https://huggingface.co/timm/vit_tiny_patch16_224.augreg_in21k_ft_in1k/resolve/main/config.json"
        ]
    },
    {
        "name": "yolov4-tiny.weights",
        "bytes": 24251276,
        "sha256": "cf9fbfd0f6d4869b35762f56100f50ed05268084078805f0e7989efe5bb8ca87",
        "sources": [
            "https://github.com/AlexeyAB/darknet/releases/download/yolov4/yolov4-tiny.weights"
        ]
    },
    {
        "name": "yolov4-tiny.cfg",
        "bytes": 3231,
        "sha256": "f858e3724962eedf3ac44e3b6cb3f0c3d9ed067c306bb831f539c578b924c90e",
        "sources": [
            "https://raw.githubusercontent.com/AlexeyAB/darknet/a298f94255a20a3198d80ea512755d9e5dddbf02/cfg/yolov4-tiny.cfg",
            "https://raw.githubusercontent.com/AlexeyAB/darknet/master/cfg/yolov4-tiny.cfg"
        ]
    },
    {
        "name": "coco.names",
        "bytes": 625,
        "sha256": "634a1132eb33f8091d60f2c346ababe8b905ae08387037aed883953b7329af84",
        "sources": [
            "https://raw.githubusercontent.com/AlexeyAB/darknet/master/data/coco.names"
        ]
    },
    {
        "name": "vtest.avi",
        "bytes": 8131690,
        "sha256": "45cddc9490be69345cbdab64ca583be65987e864ca408038e648db99e10516cf",
        "sources": [
            "https://raw.githubusercontent.com/opencv/opencv/5728f796f6860246134066b4338c31c612adde77/samples/data/vtest.avi",
            "https://raw.githubusercontent.com/opencv/opencv/master/samples/data/vtest.avi"
        ]
    },
    {
        "name": "PennFudanPed.zip",
        "bytes": 53723336,
        "sha256": "9095a9613c95586f1c7f2a327d454833d16e0f5e17e5f83d35027ffd315b48e2",
        "sources": [
            "https://www.cis.upenn.edu/~jshi/ped_html/PennFudanPed.zip"
        ]
    }
]''')

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def verified(path, item):
    return path.is_file() and path.stat().st_size == item["bytes"] and digest(path) == item["sha256"]

def check_or_fetch(root, item, fetch):
    dest = root / item["name"]
    if verified(dest, item):
        print("OK", item["name"], flush=True)
        return
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"File differs. Inspect it before replacing it manually: {dest}")
    if not fetch:
        raise FileNotFoundError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    failures = []
    for url in item["sources"]:
        try:
            req = Request(url, headers={"User-Agent": "KOAI-Vision-Lesson-7"})
            with urlopen(req, timeout=120) as response, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                if urlsplit(response.geturl()).scheme != "https":
                    raise ValueError("Only HTTPS endpoints accepted.")
                temp = Path(tmp) / "asset"
                with temp.open("wb") as out:
                    n = 0
                    while chunk := response.read(1024*1024):
                        n += len(chunk)
                        if n > item["bytes"]:
                            raise ValueError("Unexpected file size")
                        out.write(chunk)
                if not verified(temp, item):
                    raise ValueError("Source revision differs.")
                dest.hardlink_to(temp)
                print("FETCHED", item["name"], flush=True)
                return
        except (OSError, ValueError) as exc:
            failures.append(f"{urlsplit(url).hostname} {type(exc).__name__} {exc}")
    raise RuntimeError(str(failures))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true", help="Download and verify after reviewing terms.")
    mode.add_argument("--verify", action="store_true", help="Verify without a connection.")
    mode.add_argument("--list", action="store_true", help="Print file names, hashes, sources and total bytes.")
    parser.add_argument("--root", type=Path, default=Path(sys.prefix)/"share"/"koai-week07")
    opt = parser.parse_args()
    if opt.list:
        print(json.dumps(FILES, indent=2))
        print("Total bytes", sum(row["bytes"] for row in FILES))
        return
    print("Directory", opt.root, flush=True)
    problems = {}
    for item in FILES:
        try:
            check_or_fetch(opt.root, item, opt.fetch)
        except (ValueError, OSError, RuntimeError) as exc:
            problems[item["name"]] = str(exc)
    if problems:
        raise SystemExit(json.dumps(problems, indent=2))
    print("Verified", len(FILES), "files.")
if __name__ == "__main__":
    main()

