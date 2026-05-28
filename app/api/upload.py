from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.config import Settings, get_settings
from app.dependencies import get_current_user
from app.schemas.upload import UploadFaqResponse
from app.services.chroma_service import ChromaService
from app.services.embedding_service import EmbeddingService
from app.services.faq_ingest import parse_faq_xlsx

router = APIRouter(tags=["faq"])


def _get_chroma(settings: Settings) -> ChromaService:
    return ChromaService(settings, EmbeddingService(settings))


@router.post("/upload-faq", response_model=UploadFaqResponse)
async def upload_faq(
    _: Annotated[str, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: UploadFile = File(...),
) -> UploadFaqResponse:
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .xlsx files are supported",
        )

    content = await file.read()
    try:
        records = parse_faq_xlsx(content)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    documents = [record["document"] for record in records]
    embedding_service = EmbeddingService(settings)
    embeddings = embedding_service.embed_documents(documents)

    ids = [f"faq-{record['row_index']}" for record in records]
    metadatas = [
        {
            "question": record["question"],
            "answer": record["answer"],
            "row_index": record["row_index"],
        }
        for record in records
    ]

    chroma = _get_chroma(settings)
    count = chroma.replace_faq_documents(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )
    return UploadFaqResponse(ingested_count=count)
