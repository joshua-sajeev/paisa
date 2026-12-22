from fastapi import APIRouter, HTTPException, status

from backend_python.core.config import DEMO_MODE
from backend_python.db.session import engine
from backend_python.services.demo_seed import reset_and_seed_demo_data

demo_router = APIRouter(prefix="/demo", tags=["demo"])


@demo_router.get("/mode")
def get_demo_mode() -> dict[str, bool]:
    return {"enabled": DEMO_MODE}


@demo_router.post("/reset")
def reset_demo() -> dict[str, str]:
    if not DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo reset is only available when DEMO_MODE is enabled",
        )
    with engine.begin() as conn:
        reset_and_seed_demo_data(conn)
    return {"message": "Demo data reset"}
