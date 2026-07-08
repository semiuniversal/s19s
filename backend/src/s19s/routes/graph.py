from fastapi import APIRouter, Request

from s19s.models import GraphResponse, MetaTheme, ThemeSummary

router = APIRouter(prefix="/api", tags=["graph"])


@router.get("/graph", response_model=GraphResponse)
async def get_graph(request: Request) -> GraphResponse:
    return await request.app.state.store.get_all()


@router.get("/themes/summary", response_model=list[ThemeSummary])
async def get_theme_summary(request: Request) -> list[ThemeSummary]:
    return await request.app.state.store.get_theme_summary()


@router.get("/themes/meta", response_model=list[MetaTheme])
async def get_meta_themes(request: Request) -> list[MetaTheme]:
    return await request.app.state.store.get_meta_themes(request.app.state.runtime)
