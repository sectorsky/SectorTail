"""Java management router"""

from fastapi import APIRouter, Depends
from core.security import require_admin
from services.java_manager import list_installed_javas, download_java, get_required_java

router = APIRouter()


@router.get("/installed")
async def installed_javas(current_user=Depends(require_admin)):
    return {"javas": await list_installed_javas()}


@router.post("/download")
async def download_java_version(body: dict, current_user=Depends(require_admin)):
    java_ver = body.get("version", 21)
    from core.config import settings
    import os

    target = os.path.join(settings.JAVA_DIR, f"jdk-{java_ver}")
    success = await download_java(int(java_ver), target)
    return {"success": success}


@router.get("/required")
async def required_java(mc_version: str = "1.20"):
    return {"mc_version": mc_version, "java_version": get_required_java(mc_version)}
