"""Query API route."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.query.retriever import retrieve
from backend.query.generator import generate, Citation

router = APIRouter()


class QueryRequest(BaseModel):
    query: str
    subject_filter: str | None = None
    top_k: int | None = None


class CitationOut(BaseModel):
    chunk_id: str
    subject: str | None
    week: int | None
    topic: str | None
    page_num: int | None
    text_snippet: str


class QueryResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    model: str
    input_tokens: int
    output_tokens: int


def _citation_to_out(c: Citation) -> CitationOut:
    return CitationOut(
        chunk_id=c.chunk_id,
        subject=c.subject,
        week=c.week,
        topic=c.topic,
        page_num=c.page_num,
        text_snippet=c.text_snippet,
    )


@router.post("/query", response_model=QueryResponse)
async def query_notes(request: QueryRequest) -> QueryResponse:
    """Retrieve relevant chunks and generate an answer using Claude."""
    chunks = retrieve(
        query=request.query,
        subject_filter=request.subject_filter,
        top_k=request.top_k,
    )

    result = generate(query=request.query, chunks=chunks)

    return QueryResponse(
        answer=result.answer,
        citations=[_citation_to_out(c) for c in result.citations],
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
