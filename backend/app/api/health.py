"""健康檢查端點：確認後端有在運作。"""

from fastapi import APIRouter

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict[str, str]:
    """回傳 {"status": "ok"}，用來確認伺服器已啟動。"""
    return {"status": "ok"}
