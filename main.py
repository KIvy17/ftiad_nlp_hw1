import json
from typing import List, Optional, Dict

import uvicorn
from fastapi import FastAPI, Request, Depends
from pydantic import BaseModel
from contextlib import asynccontextmanager
from law_parser import LawLinkParser


class LawLink(BaseModel):
    law_id: Optional[int] = None
    article: Optional[str] = None
    point_article: Optional[str] = None
    subpoint_article: Optional[str] = None


class LinksResponse(BaseModel):
    links: List[LawLink]


class TextRequest(BaseModel):
    text: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Загрузка данных при старте
    with open("law_aliases.json", "r", encoding="utf-8") as file:
        codex_aliases = json.load(file)
    
    app.state.codex_aliases = codex_aliases
    app.state.parser = LawLinkParser(codex_aliases)
    print("Сервис запущен")
    yield
    # Очистка при завершении
    del codex_aliases
    print("Сервис остановлен")


def get_parser(request: Request) -> LawLinkParser:
    return request.app.state.parser


app = FastAPI(
    title="Law Links Service",
    description="Сервис для выделения юридических ссылок из текста",
    version="1.0.0",
    lifespan=lifespan
)


@app.post("/detect")
async def get_law_links(
    data: TextRequest,
    request: Request,
    parser: LawLinkParser = Depends(get_parser),
    ) -> LinksResponse:
    """
    Извлекает юридические ссылки из текста
    """
    try:
        extracted_links = parser.extract_law_links(data.text)
        
        law_links = []
        for link_data in extracted_links:
            law_link = LawLink(
                law_id=link_data.get('law_id'),
                article=link_data.get('article'),
                point_article=link_data.get('point_article'),
                subpoint_article=link_data.get('subpoint_article')
            )
            law_links.append(law_link)
        
        return LinksResponse(links=law_links)
        
    except Exception as e:
        print(f"Ошибка обработки: {e}")
        return LinksResponse(links=[])


@app.get("/health")
async def health_check():
    """
    Проверка состояния сервиса
    """
    return {"status": "healthy"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8978)