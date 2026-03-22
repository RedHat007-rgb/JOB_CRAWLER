import logging
from typing import List, Tuple
import numpy as np
from sentence_transformers import SentenceTransformer
from pymilvus import connections, Collection, DataType, FieldSchema, CollectionSchema
import time

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """SBERT embeddings + Milvus vector database for semantic job matching"""
    
    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL
        self.embedding_dim = settings.EMBEDDING_DIMENSION
        self.model = None
        self.milvus_connected = False
        self._initialize_model()
        self._initialize_milvus()
    
    def _initialize_model(self):
        """Load SBERT model for embeddings"""
        try:
            logger.info(f"Loading embedding model: {self.model_name}")
            self.model = SentenceTransformer(self.model_name)
            logger.info("✅ Embedding model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise
    
    def _initialize_milvus(self):
        """Initialize Milvus vector database connection"""
        try:
            logger.info(f"Connecting to Milvus at {settings.MILVUS_HOST}:{settings.MILVUS_PORT}")
            
            connections.connect(
                alias="default",
                host=settings.MILVUS_HOST,
                port=settings.MILVUS_PORT,
                pool_size=30,
            )
            
            self._create_jobs_collection()
            self.milvus_connected = True
            logger.info("✅ Milvus connected successfully")
        except Exception as e:
            logger.warning(f"Milvus not available yet: {e}. Will retry on first use.")
            self.milvus_connected = False
    
    def _create_jobs_collection(self):
        """Create or load the jobs embeddings collection"""
        collection_name = "job_embeddings"
        
        try:
            # Check if collection exists
            existing_collections = connections.list_collections(alias="default")
            if collection_name in existing_collections:
                logger.info(f"Using existing collection: {collection_name}")
                return
            
            # Create new collection schema
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=False),
                FieldSchema(name="job_id", dtype=DataType.INT64),
                FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=self.embedding_dim),
                FieldSchema(name="title", dtype=DataType.VARCHAR, max_length=500),
                FieldSchema(name="company", dtype=DataType.VARCHAR, max_length=255),
                FieldSchema(name="location", dtype=DataType.VARCHAR, max_length=200),
                FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=50),
                FieldSchema(name="timestamp", dtype=DataType.INT64),
            ]
            
            schema = CollectionSchema(
                fields=fields,
                description="Job embeddings for semantic similarity search"
            )
            
            collection = Collection(name=collection_name, schema=schema)
            
            # Create index
            index_params = {
                "index_type": "IVF_FLAT",
                "metric_type": "COSINE",
                "params": {"nlist": 1024}
            }
            collection.create_index(field_name="embedding", index_params=index_params)
            logger.info(f"✅ Created collection: {collection_name}")
        
        except Exception as e:
            logger.error(f"Error creating collection: {e}")
            raise
    
    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for a text"""
        if not self.model:
            raise RuntimeError("Embedding model not initialized")
        
        # Clean and normalize text
        text = text.strip()[:2000]  # Limit to 2000 chars
        
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.astype(np.float32)
    
    def embed_job(self, job_id: int, title: str, description: str, company: str, 
                  location: str, source: str) -> Tuple[int, np.ndarray]:
        """
        Generate embedding for a job posting
        
        Returns:
            Tuple of (embedding_id, embedding_vector)
        """
        # Combine title, description, and metadata for richer embedding
        combined_text = f"Job Title: {title}\nCompany: {company}\nLocation: {location}\n\nDescription: {description[:1500]}"
        
        embedding = self.embed_text(combined_text)
        
        # Generate unique embedding ID (using job_id as base)
        embedding_id = int(f"{job_id}{int(time.time()) % 10000}")
        
        return embedding_id, embedding
    
    def store_job_embedding(self, job_id: int, embedding_id: int, embedding: np.ndarray,
                           title: str, company: str, location: str, source: str):
        """Store job embedding in Milvus"""
        if not self.milvus_connected:
            logger.warning("Milvus not connected, skipping embedding storage")
            return
        
        try:
            collection = Collection("job_embeddings")
            
            # Prepare data
            data = {
                "id": [embedding_id],
                "job_id": [job_id],
                "embedding": [embedding],
                "title": [title[:500]],
                "company": [company[:255]],
                "location": [location[:200]],
                "source": [source[:50]],
                "timestamp": [int(time.time())],
            }
            
            # Insert
            collection.insert(data)
            collection.flush()
            
            logger.debug(f"Stored embedding for job {job_id}")
        
        except Exception as e:
            logger.error(f"Error storing embedding: {e}")
    
    def search_similar_jobs(self, query_embedding: np.ndarray, top_k: int = 10,
                           filters: dict = None) -> List[Tuple[int, float]]:
        """
        Search for similar jobs using semantic similarity
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return
            filters: Optional filters (company, location, source, etc.)
        
        Returns:
            List of (job_id, similarity_score) tuples
        """
        if not self.milvus_connected:
            logger.warning("Milvus not connected, cannot search embeddings")
            return []
        
        try:
            collection = Collection("job_embeddings")
            
            # Search parameters
            search_params = {
                "metric_type": "COSINE",
                "params": {"nprobe": 10}
            }
            
            # Perform search
            results = collection.search(
                data=[query_embedding.astype(np.float32)],
                anns_field="embedding",
                param=search_params,
                limit=top_k,
                output_fields=["job_id"]
            )
            
            # Extract results
            matches = []
            if results and len(results) > 0:
                for hit in results[0]:
                    job_id = hit.entity.get("job_id")
                    distance = hit.distance  # COSINE distance (lower is better similarity)
                    similarity_score = 1 - distance  # Convert to similarity score (0-1)
                    matches.append((job_id, similarity_score))
            
            return sorted(matches, key=lambda x: x[1], reverse=True)
        
        except Exception as e:
            logger.error(f"Error during similarity search: {e}")
            return []
    
    def embed_user_profile(self, skills: List[str], roles: List[str], 
                          location: str = "Remote") -> np.ndarray:
        """
        Generate embedding for user profile
        
        Args:
            skills: List of user skills (e.g., ["Python", "React", "AWS"])
            roles: List of desired job roles (e.g., ["Senior Developer"])
            location: Desired location
        
        Returns:
            User profile embedding vector
        """
        profile_text = f"""
        Skills: {', '.join(skills)}
        Desired Roles: {', '.join(roles)}
        Location: {location}
        I am looking for a position that matches these skills and roles.
        """
        
        return self.embed_text(profile_text)


# Global embedding service instance
_embedding_service = None


def get_embedding_service() -> EmbeddingService:
    """Get or create global embedding service"""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
