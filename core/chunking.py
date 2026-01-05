from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import numpy as np
from sentence_transformers import SentenceTransformer
import re

@dataclass
class Chunk:
    id: str
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)

class HybridChunker:
    def __init__(self, model_name: str = "mixedbread-ai/mxbai-embed-large-v1"):
        """
        Initialize the HybridChunker.
        
        Args:
            model_name: The name of the sentence-transformer model to use for semantic chunking.
        """
        # Load the model only when needed (lazy loading could be better, but we'll do it in init for now)
        # Note: This might download the model on first run.
        self.model = SentenceTransformer(model_name)
        
    def chunk(self, extracted_data: Dict[str, Any]) -> List[Chunk]:
        """
        Processes a single pre-extracted file (summary, article, or fragment).
        
        Strategy:
        - Input is already clean and focused (one Article or one Summary).
        - If text is short (< 1000 chars), keep as Single Chunk.
        - If text is long (> 1000 chars), split semantically.
        """
        file_id = extracted_data.get("file_id", "unknown")
        text = extracted_data.get("content", "")
        metadata = extracted_data.get("metadata", {})
        
        if not text:
            return []
            
        chunks = []
        
        # Decide Strategy based on length
        if len(text) > 1000:
            # Long content -> Semantic Split
            # We use the file_id as the base for the new chunk IDs
            chunks = self._semantic_chunking(text, file_id, metadata)
        else:
            # Short content -> Keep as is
            chunks.append(Chunk(
                id=f"{file_id}_0",
                text=text,
                metadata={**metadata, "strategy": "simple"}
            ))
            
        return chunks

    def _semantic_chunking(self, text: str, id_prefix: str, metadata: Dict[str, Any], window_size: int = 1) -> List[Chunk]:
        """
        Splits text into chunks based on semantic similarity between consecutive sentences.
        """
        # 1. Split into sentences (simple regex split)
        # Note: For production, use a proper sentence tokenizer like nltk
        sentences = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return []
            
        # 2. Embed sentences
        embeddings = self.model.encode(sentences)
        
        # 3. Calculate cosine distances between adjacent sentences (or window)
        distances = []
        for i in range(len(embeddings) - 1):
            sim = np.dot(embeddings[i], embeddings[i+1]) / (np.linalg.norm(embeddings[i]) * np.linalg.norm(embeddings[i+1]))
            distance = 1 - sim
            distances.append(distance)
            
        # 4. Determine breakpoints
        # We use a percentile to determine the threshold for splitting
        # High distance = low similarity = good place to split
        if not distances:
            return [Chunk(id=f"{id_prefix}_0", text=text, metadata={**metadata, "strategy": "semantic"})]
            
        breakpoint_percentile = 80 # Split at the top 20% most dissimilar transitions
        threshold = np.percentile(distances, breakpoint_percentile)
        
        indices_to_split = [i + 1 for i, d in enumerate(distances) if d >= threshold]
        
        # 5. Create chunks
        chunks = []
        start_idx = 0
        chunk_count = 0
        
        for end_idx in indices_to_split:
            chunk_text = " ".join(sentences[start_idx:end_idx])
            chunks.append(Chunk(
                id=f"{id_prefix}_{chunk_count}",
                text=chunk_text,
                metadata={**metadata, "strategy": "semantic"}
            ))
            chunk_count += 1
            start_idx = end_idx
            
        # Add the last chunk
        if start_idx < len(sentences):
            chunk_text = " ".join(sentences[start_idx:])
            chunks.append(Chunk(
                id=f"{id_prefix}_{chunk_count}",
                text=chunk_text,
                metadata={**metadata, "strategy": "semantic"}
            ))
            
        return chunks

    def _semantic_chunking(self, text: str, id_prefix: str, metadata: Dict[str, Any], window_size: int = 1) -> List[Chunk]:
        """
        Splits text into chunks based on semantic similarity between consecutive sentences.
        """
        # 1. Split into sentences (simple regex split)
        # Note: For production, use a proper sentence tokenizer like nltk
        sentences = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return []
            
        # 2. Embed sentences
        embeddings = self.model.encode(sentences)
        
        # 3. Calculate cosine distances between adjacent sentences (or window)
        distances = []
        for i in range(len(embeddings) - 1):
            sim = np.dot(embeddings[i], embeddings[i+1]) / (np.linalg.norm(embeddings[i]) * np.linalg.norm(embeddings[i+1]))
            distance = 1 - sim
            distances.append(distance)
            
        # 4. Determine breakpoints
        # We use a percentile to determine the threshold for splitting
        # High distance = low similarity = good place to split
        if not distances:
            return [Chunk(id=f"{id_prefix}_0", text=text, metadata={**metadata, "strategy": "semantic"})]
            
        breakpoint_percentile = 80 # Split at the top 20% most dissimilar transitions
        threshold = np.percentile(distances, breakpoint_percentile)
        
        indices_to_split = [i + 1 for i, d in enumerate(distances) if d >= threshold]
        
        # 5. Create chunks
        chunks = []
        start_idx = 0
        chunk_count = 0
        
        for end_idx in indices_to_split:
            chunk_text = " ".join(sentences[start_idx:end_idx])
            chunks.append(Chunk(
                id=f"{id_prefix}_{chunk_count}",
                text=chunk_text,
                metadata={**metadata, "strategy": "semantic"}
            ))
            chunk_count += 1
            start_idx = end_idx
            
        # Add the last chunk
        if start_idx < len(sentences):
            chunk_text = " ".join(sentences[start_idx:])
            chunks.append(Chunk(
                id=f"{id_prefix}_{chunk_count}",
                text=chunk_text,
                metadata={**metadata, "strategy": "semantic"}
            ))
            
        return chunks
