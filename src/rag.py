import logging
import chromadb
from sentence_transformers import SentenceTransformer
from src.config import EMBEDDING_MODEL, COLLECTION_NAME, RAG_RESULTS_COUNT, CHROMA_DB_PATH

logger = logging.getLogger(__name__)

logger.info("Loading embedding model...")
embedder = SentenceTransformer(EMBEDDING_MODEL)
chroma = chromadb.PersistentClient(path=CHROMA_DB_PATH)
collection = chroma.get_or_create_collection(COLLECTION_NAME)
logger.info(f"RAG ready. Collection '{COLLECTION_NAME}' has {collection.count()} entries")

KNOWN_COMPANIES = {d["company"] for d in COMPANY_KNOWLEDGE if d["company"] != "general"}

def load_knowledge_base():
    ids = [d["id"] for d in COMPANY_KNOWLEDGE]
    texts = [d["text"] for d in COMPANY_KNOWLEDGE]
    metadatas = [{"company": d["company"]} for d in COMPANY_KNOWLEDGE]
    embeddings = embedder.encode(texts).tolist()

    collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
    logger.info(f"Knowledge base synced: {len(ids)} entries")

def retrieve_company_context(company_name: str, role: str) -> str:
    name = company_name.lower().strip()
    matched = next((c for c in KNOWN_COMPANIES if c in name), None)

    if not matched:
        logger.info(f"No knowledge-base entry for company '{company_name}'")
        return "No specific company information available."

    query = f"{company_name} {role} culture interview hiring"
    query_embedding = embedder.encode([query]).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=RAG_RESULTS_COUNT,
        where={"company": matched},
    )
    docs = results["documents"][0]
    logger.info(f"Retrieved {len(docs)} chunks for '{matched}' (query: {query})")
    return "\n\n".join(docs) if docs else "No specific company information available."

load_knowledge_base()
