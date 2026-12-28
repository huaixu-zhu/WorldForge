"""项目相关 API 路由。"""

from fastapi import APIRouter, Query, Response

from app.schemas.map import ProjectImportRequest
from app.schemas.project import ProjectCopyRequest, ProjectCreate, ProjectUpdate
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", status_code=201)
def create_project(payload: ProjectCreate):
    return {"data": project_service.create_project(payload)}


@router.post("/import", status_code=201)
def import_project(payload: ProjectImportRequest):
    return {"data": project_service.import_project(payload)}


@router.get("")
def list_projects(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    items, total = project_service.list_projects(limit, offset)
    return {
        "data": items,
        "meta": {"total": total, "limit": limit, "offset": offset},
    }


@router.get("/{project_id}")
def get_project(project_id: str):
    return {"data": project_service.get_project(project_id)}


@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    return {"data": project_service.update_project(project_id, payload)}


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str):
    project_service.delete_project(project_id)
    return Response(status_code=204)


@router.post("/{project_id}/copy", status_code=201)
def copy_project(project_id: str, payload: ProjectCopyRequest):
    return {"data": project_service.copy_project(project_id, payload.name)}
