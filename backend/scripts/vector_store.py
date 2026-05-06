import os
# import google.generativeai as genai # REMOVED DUE TO HANGS
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

class VectorStore:
    def __init__(self):
        # 1. Setup Supabase
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")
        
        if not url or not key:
            print("Warning: SUPABASE_URL or SUPABASE_KEY not found in .env. Database features will be disabled.")
            self.supabase = None
        else:
            self.supabase: Client = create_client(url, key)

        # 2. Setup Embedding Model
        # gemini-embedding-001 outputs 3072 dims
        self.embedding_model = "models/gemini-embedding-001"
        
        # Ensure API Key is loaded for Gemini
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY or GOOGLE_GENERATIVE_AI_API_KEY missing.")
        # genai.configure(api_key=api_key) # REMOVED DUE TO HANGS

    def embed_text(self, text: str):
        """MOCK: Returns zero vector to avoid Gemini hangs."""
        return [0.0] * 3072

    def upload_image(self, file_path: str, bucket_name: str = "question_images"):
        """
        Uploads the cropped image to Supabase Storage and returns the public URL.
        """
        if not self.supabase: return None
        
        filename = os.path.basename(file_path)
        try:
            with open(file_path, 'rb') as f:
                self.supabase.storage.from_(bucket_name).upload(
                    path=filename,
                    file=f,
                    file_options={"content-type": "image/png"}
                )
            # Get Public URL
            return self.supabase.storage.from_(bucket_name).get_public_url(filename)
        except Exception as e:
            # If file already exists, just return the URL
            if "Duplicate" in str(e) or "already exists" in str(e):
                 return self.supabase.storage.from_(bucket_name).get_public_url(filename)
            print(f"Upload failed for {filename}: {e}")
            return None

    def add_question(self, question_data: dict):
        """
        Inserts the question metadata + embedding into the 'questions' table.
        """
        if not self.supabase: return
        
        try:
            self.supabase.table("questions").insert(question_data).execute()
            print(f"Stored in DB: {question_data.get('id', 'Unknown')}")
        except Exception as e:
            print(f"Database Insert Error: {e}")
    
    def get_full_question_context(self, paper_id: str, question_number: int):
        """
        Retrieves ALL parts of a question (text + diagrams) ordered by sequence_order.
        Returns a single consolidated dictionary.
        """
        if not self.supabase: return None
        
        try:
            # Fetch all rows for this question
            response = self.supabase.table("questions") \
                .select("*") \
                .eq("paper_id", paper_id) \
                .eq("question_number", question_number) \
                .order("sequence_order", desc=False) \
                .execute()
            
            rows = response.data
            if not rows: return None
            
            # Reconstruct the full content
            full_text_parts = []
            images = []
            
            for row in rows:
                part_label = row.get('part', '')
                content = row.get('content_description', '')
                image_url = row.get('image_path')
                is_diagram = row.get('is_diagram', False)
                
                # Format: "(a) [Text content]" or "[DIAGRAM] Description"
                if is_diagram:
                    full_text_parts.append(f"\n[DIAGRAM from Part {part_label}]: {content}")
                    if image_url: images.append(image_url)
                else:
                    if part_label:
                        full_text_parts.append(f"\n({part_label}) {content}")
                    else:
                        full_text_parts.append(f"\n{content}")
                        
                if image_url and not is_diagram:
                    images.append(image_url)
            
            combined_text = "\n".join(full_text_parts)
            
            return {
                "paper_id": paper_id,
                "question_number": question_number,
                "full_text": combined_text,
                "images": list(set(images)), # Dedupe
                "metadata": rows[0] # Return first row as representative
            }
            
        except Exception as e:
            print(f"Error fetching full context for {paper_id} Q{question_number}: {e}")
            return None

    def similarity_search(self, query: str, match_count: int = 5):
        """
        1. Embeds Query.
        2. Calls RPC 'match_questions'.
        3. Dedupes by Question ID.
        4. Fetches FULL context for each unique Question.
        """
        if not self.supabase: return []
        
        # 1. Embed
        query_vector = self.embed_text(query)
        if not query_vector: return []
        
        try:
            # 2. RPC Call
            # match_threshold can be tuned. 0.5 is a starting point.
            rpc_params = {
                "query_embedding": query_vector,
                "match_threshold": 0.5, 
                "match_count": match_count * 2 # Fetch more to account for deduping
            }
            response = self.supabase.rpc("match_questions", rpc_params).execute()
            hits = response.data
            
            if not hits: return []
            
            # 3. Dedupe by (paper_id, question_number)
            seen_questions = set()
            unique_results = []
            
            for hit in hits:
                pid = hit.get('paper_id')
                qnum = hit.get('question_number')
                key = (pid, qnum)
                
                if key not in seen_questions:
                    seen_questions.add(key)
                    # 4. Fetch Full Context
                    full_context = self.get_full_question_context(pid, qnum)
                    if full_context:
                        # Append the similarity score from the hit for ranking
                        full_context['similarity'] = hit.get('similarity')
                        unique_results.append(full_context)
                        
                if len(unique_results) >= match_count:
                    break
                    
            return unique_results
            
        except Exception as e:
            print(f"Similarity search failed: {e}")
            return []
