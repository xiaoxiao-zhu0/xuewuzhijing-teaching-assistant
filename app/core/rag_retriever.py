from app.services.retrieval_service import retrieve


class RAGRetriever:
    def retrieve(self, query, top_k=6, *, username):
        return retrieve(username, query, top_k)


rag_retriever = RAGRetriever()
