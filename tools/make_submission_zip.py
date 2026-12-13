"""產生繳交用的 ZIP：所有 git 追蹤的檔案 + 已建置的前端網頁（frontend/build/web）。

用法（在專案最外層資料夾）：
    cd frontend && flutter build web --no-web-resources-cdn && cd ..
    uv run python tools/make_submission_zip.py
輸出：smart-home-energy.zip（解壓後是 smart-home-energy/ 資料夾）
"""

import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend" / "build" / "web"
OUT = ROOT / "smart-home-energy.zip"


def main() -> None:
    if not (WEB / "index.html").is_file():
        sys.exit("找不到 frontend/build/web：請先在 frontend/ 執行 flutter build web --no-web-resources-cdn")
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    files = [ROOT / f for f in tracked] + [p for p in WEB.rglob("*") if p.is_file()]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            if path.is_file():
                zf.write(path, Path("smart-home-energy") / path.relative_to(ROOT))
    print(f"已產生 {OUT.name}（{len(files)} 個檔案，{OUT.stat().st_size / 1e6:.1f} MB）")


if __name__ == "__main__":
    main()
