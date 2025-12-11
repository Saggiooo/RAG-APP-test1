import os
import time
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from docling.document_converter import DocumentConverter
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Percorso globale dove salvare i dati dei vari progetti
# (Verranno create sottocartelle tipo: ./rag_storage/progetto_A, ./rag_storage/progetto_B)
BASE_STORAGE_PATH = os.path.abspath("./rag_storage")

class ProjectIndexer:
    def __init__(self, project_id: str):
        """
        Inizializza l'indexer per un progetto specifico.
        Ogni progetto ha il suo DB separato per non mischiare i contesti.
        """
        self.project_id = project_id
        self.project_db_path = os.path.join(BASE_STORAGE_PATH, project_id)
        
        # Assicuriamoci che la cartella esista
        os.makedirs(self.project_db_path, exist_ok=True)

        print(f"--- [Indexer] Inizializzazione contesto per Progetto: {project_id} ---")
        
        # Setup Embeddings (EmbeddingGemma 300M)
        self.embedding_model = OllamaEmbeddings(
            model="embeddinggemma", 
            base_url="http://127.0.0.1:11434"
        )
        
        # Connessione al DB specifico del progetto
        self.vector_db = Chroma(
            persist_directory=self.project_db_path,
            embedding_function=self.embedding_model,
            collection_name=f"collection_{project_id}" # Nome univoco per sicurezza
        )

    def index_file(self, file_path: str):
        """
        Legge un file, lo pulisce, cancella le vecchie versioni dal DB e inserisce la nuova.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Il file non esiste: {file_path}")

        print(f"--> [Docling] Parsing del file: {file_path}...")
        try:
            # 1. Conversione Documento (Docling legge PDF, DOCX, Immagini, ecc.)
            converter = DocumentConverter()
            result = converter.convert(file_path)
            # Usiamo Markdown perché mantiene la struttura semantica (titoli, tabelle) meglio del testo puro
            text_content = result.document.export_to_markdown()
            
            if not text_content:
                print("⚠️ Attenzione: Docling non ha estratto testo.")
                return False

            # 2. Chunking (Divisione in pezzi)
            # EmbeddingGemma supporta finestre grandi, quindi usiamo chunk generosi (1000 char)
            splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
            chunks = splitter.create_documents(
                [text_content], 
                metadatas=[{"source": file_path, "project": self.project_id}]
            )
            
            print(f"--> [Chunking] Generati {len(chunks)} frammenti.")

            # 3. PULIZIA PREVENTIVA (Update Logic)
            # Prima di aggiungere, cancelliamo i vecchi chunk di QUESTO file specifico
            # per evitare duplicati se l'utente ha modificato il file.
            print(f"--> [DB Update] Rimozione vecchie versioni di {os.path.basename(file_path)}...")
            
            # Nota: Chroma a volte lancia errori se la collezione è vuota, gestiamo col try
            try:
                existing_ids = self.vector_db.get(where={"source": file_path})['ids']
                if existing_ids:
                    self.vector_db.delete(ids=existing_ids)
                    print(f"    - Rimossi {len(existing_ids)} frammenti obsoleti.")
            except Exception as e:
                print(f"    - Nessuna versione precedente trovata o DB nuovo ({e}).")

            # 4. Inserimento Nuovi Dati
            print("--> [DB Insert] Indicizzazione nuovi vettori con EmbeddingGemma...")
            self.vector_db.add_documents(chunks)
            print("--> Successo. File indicizzato.")
            return True

        except Exception as e:
            print(f"❌ Errore critico durante l'indicizzazione: {str(e)}")
            raise e