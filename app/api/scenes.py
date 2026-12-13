from fastapi import APIRouter, Depends
from nexus import get_current_user_id_required

from app.services.scene_service import SceneService

router = APIRouter(tags=["场景"])


@router.get("/scenes")
async def list_scenes(
    _user_id: str = Depends(get_current_user_id_required),
) -> dict[str, object]:
    service = SceneService()
    return {
        "scenes": service.list_scenes(),
        "quick_templates": service.list_quick_templates(),
    }
