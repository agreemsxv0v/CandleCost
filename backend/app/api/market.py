from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.services import indices

router = APIRouter(prefix="/market", tags=["market"], dependencies=[Depends(current_user)])


@router.get("/indices")
def market_indices(db: Session = Depends(get_db)):
    return indices.index_summary(db)
