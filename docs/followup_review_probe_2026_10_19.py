import os,sys,tempfile,json,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
with tempfile.TemporaryDirectory(prefix='teaching-followup-review-') as temporary:
 root=Path(temporary)
 os.environ.update(APP_ENV='test',APP_ENV_FILE=str(root/'absent.env'),APP_DATA_DIR=str(root),DATABASE_URL='sqlite:///'+(root/'test.db').as_posix(),LLM_MODE='offline',EMBEDDING_BACKEND='lexical',RATE_LIMIT_ENABLED='false')
 from app.database import init_db,SessionLocal,engine
 from app.models.knowledge import Knowledge
 from app.models.upload_asset import UploadAsset
 from app.services.retrieval_service import retrieve
 import app.services.retrieval_service as retrieval
 from app.services.fusion_service import fusion_service
 import app.services.fusion_service as fusion
 import app.services.llm_service as llm
 from app.services.text_chunker import chunk_records
 from app.api.llm import _prepare
 from app.main import app
 from fastapi.testclient import TestClient
 init_db()
 with SessionLocal() as db:
  db.add_all([Knowledge(username='review',title='操作系统笔记',content='死锁的四个必要条件是互斥、占有且等待、不可剥夺、循环等待。'),Knowledge(username='review',title='算法笔记',content='LRU缓存淘汰最近最少使用的页面，维护访问顺序。')]);db.commit()
 out={}
 hits=retrieve('review','死锁的四个必要条件')
 out['explicit_keyword_retrieval']={'hits':len(hits),'first_title':hits[0]['filename'] if hits else None}
 hits=retrieve('review','大家拿着东西等别人松手，程序卡住了，这属于哪种问题？')
 out['paraphrase_without_shared_terms']={'hits':len(hits),'scope':'handcrafted lexical limitation example, not a benchmark'}
 msgs=[{'role':'user','content':'解释LRU缓存淘汰算法'},{'role':'assistant','content':'LRU淘汰最近最少使用的页面。'},{'role':'user','content':'那它有哪些缺点？'}]
 _,hits=_prepare('review',{},msgs)
 out['followup_with_bounded_context']={'hits':len(hits)}
 with patch.object(retrieval,'tokenize',wraps=retrieval.tokenize) as counted:
  retrieve('review','死锁的四个必要条件')
  out['warm_retrieval_tokenize_calls']={'document_count':2,'calls':counted.call_count,'scope':'warm query; candidate token counts reused from bounded cache'}
 with patch.object(fusion,'LLM_MODE','local'),patch.object(llm,'LLM_MODE','local'),patch.object(llm.llm_service,'_local_request',side_effect=RuntimeError('synthetic model unavailable')):
  result=fusion_service.fusion_to_instruction_set({'topic':'二叉树遍历'},username='review')
  out['mocked_local_model_failure']={'instruction_returned':bool(result['instruction_set']),'reported_mode':result['generation_meta']['mode'],'reported_is_template':result['generation_meta']['is_template'],'scope':'local endpoint fully mocked; no external call'}
 sample='[第 1 页]\n'+'第一页事实。'*8+'\n[第 2 页]\n'+'第二页事实。'*8
 records=chunk_records(sample)
 out['cross_page_citation']={'chunks':len(records),'first_location':records[0]['location'],'first_chunk_contains_both_pages':'[第 1 页]' in records[0]['content'] and '[第 2 页]' in records[0]['content']}
 with TestClient(app,raise_server_exceptions=False) as client:
  client.post('/api/auth/register',json={'username':'review_asset','password':'synthetic-review-only'})
  client.post('/api/auth/login',json={'username':'review_asset','password':'synthetic-review-only'})
  uploaded=client.post('/api/file/parse',files={'file':('synthetic.txt',b'synthetic delete proof','text/plain')}).json()['data']['asset_id']
  with SessionLocal() as db:
   asset=db.get(UploadAsset,uploaded);asset_path=root/asset.storage_key
  with patch.object(Path,'unlink',side_effect=PermissionError('synthetic locked file')):
   response=client.delete('/api/file/assets/'+uploaded)
  with SessionLocal() as db:
   row_exists=db.get(UploadAsset,uploaded) is not None
  out['attachment_delete_when_file_locked']={'http_status':response.status_code,'database_row_exists':row_exists,'raw_file_exists':asset_path.is_file(),'scope':'fully disposable upload and database'}
 engine.dispose()
 target=Path('docs/FOLLOWUP_FIX_EVIDENCE_2026-10-19.json')
 target.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(out,ensure_ascii=False,indent=2))
