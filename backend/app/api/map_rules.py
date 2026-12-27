"""地图规则目录 API。"""

from fastapi import APIRouter

from app.services.map_check import RULE_DEFINITIONS

router = APIRouter(prefix="/map-rules", tags=["map-rules"])


@router.get("")
def list_map_rules():
    return {"data": {"rules": RULE_DEFINITIONS}}
