from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.incident import IncidentsPageOut
from app.services.incident_service import get_incidents_page

router = APIRouter(tags=["incidents"])


@router.get("/incidents", response_model=IncidentsPageOut)
def get_incidents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sensor_id: str | None = Query(default=None),
    is_open: bool | None = Query(
        default=None,
        description="Filtrar por incidentes en curso o terminados",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incidents, pagination = get_incidents_page(
        db=db,
        page=page,
        page_size=page_size,
        sensor_id=sensor_id,
        is_open=is_open,
    )

    return {"items": incidents, "pagination": pagination}
