"""路由聚合：所有 API 统一挂载到 /api/v1。"""

from fastapi import APIRouter

from app.api import ai, health, map_rules, maps, projects, tianditu

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(projects.router)
api_router.include_router(maps.router)
api_router.include_router(map_rules.router)
api_router.include_router(tianditu.router)
api_router.include_router(ai.router)
api_router.include_router(ai.operations_router)
