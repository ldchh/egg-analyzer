from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyzer import analyze_image


def main() -> None:
    img_dir = Path("图片")
    if not img_dir.exists():
        raise SystemExit("图片/ 目录不存在")

    paths = sorted([p for p in img_dir.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")])
    print(f"count={len(paths)}")
    for p in paths:
        res = analyze_image(p.read_bytes())
        ok = bool(res.get("ok"))
        if not ok:
            print(f"{p.name}\tFAIL\t{res.get('error')}")
            continue
        stats = res.get("stats")
        score = res.get("score")
        method = res.get("method")
        print(f"{p.name}\t{method}\t{stats}\t{score}")


if __name__ == "__main__":
    main()
