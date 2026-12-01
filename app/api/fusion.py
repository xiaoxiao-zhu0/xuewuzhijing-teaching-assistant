from app.security import request_username
from fastapi import APIRouter, Body, HTTPException, Request
from typing import Any, Dict, List

from app.services.fusion_service import fusion_service
from app.config import LLM_MODE
from app.services.retrieval_service import retrieve_assets
from app.services.generation_provenance import proof

router = APIRouter()


@router.post('/fusion/generate_instruction')
def generate_instruction_set(
    request: Request,
    requirements: Dict[str, Any] = Body(...),
    conversation_history: List[Dict[str, str]] = Body(default=[]),
    refs: List[Dict[str, Any]] = Body(default=[]),
    rag_chunks: List[str] = Body(default=[]),
    allow_external_sources: bool = Body(default=False),
    asset_ids: List[str] = Body(default=[]),
    use_knowledge: bool = Body(default=True),
    knowledge_ids: List[int] | None = Body(default=None, max_length=100),
):
    try:
        username = request_username(request)
        requirements = {**requirements, 'knowledge_ids': knowledge_ids}
        external_blocked = LLM_MODE == 'api' and not allow_external_sources
        if asset_ids and not external_blocked:
            query = str(requirements.get('topic') or '教学资料')
            hits = retrieve_assets(username, asset_ids, query)
            refs = [{'name': hit['filename'], 'content': hit['content'], 'citation': hit['citation']} for hit in hits]
        result = fusion_service.fusion_to_instruction_set(requirements, conversation_history,
            [] if external_blocked else refs, [], username='' if external_blocked or not use_knowledge else username)
        meta = result['generation_meta']
        meta['generation_proof'] = proof(result['instruction_set'], meta, username)
        meta['lesson_proof'] = proof(result['instruction_set'].get('lesson_plan'), meta, username)
        return {
            'code': 0,
            'data': {
                'instruction_set': result.get('instruction_set', {}),
                'rag_chunks': result.get('rag_chunks', []),
                'generation_meta': result.get('generation_meta', {}),
                'coach_questions': result.get('instruction_set', {}).get('coach_questions', []),
                'dialogue_summary': result.get('instruction_set', {}).get('dialogue_summary', ''),
                'missing_information': result.get('instruction_set', {}).get('missing_information', []),
            },
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")
