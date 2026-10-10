"""Java management router"""

from core.dependencies import AdminUser
from fastapi import APIRouter
from services.java_manager import download_java, get_required_java, list_installed_javas

router = APIRouter()


@router.get("/installed")
async def installed_javas(*, current_user: AdminUser):
    return {"javas": await list_installed_javas()}


@router.post("/download")
async def download_java_version(*, body: dict, current_user: AdminUser):
    java_ver = body.get("version", 21)
    import os

    from core.config import settings

    target = os.path.join(settings.JAVA_DIR, f"jdk-{java_ver}")
    success = await download_java(int(java_ver), target)
    return {"success": success}


@router.get("/required")
async def required_java(mc_version: str = "1.20"):
    return {"mc_version": mc_version, "java_version": get_required_java(mc_version)}
