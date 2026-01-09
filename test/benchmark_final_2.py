import requests
import pandas as pd
import time
from datetime import datetime
import torch

# --- LIBRERIE PER SCORING AUTOMATICO ---
from rouge_score import rouge_scorer
from sentence_transformers import SentenceTransformer, util

# ---------------------------------------------------------
# 1. SETUP METRICHE DI VALUTAZIONE
# ---------------------------------------------------------
print("⏳ Caricamento modelli di valutazione (ROUGE & Embeddings)...")
# Carichiamo lo stesso modello usato dai provider per coerenza spaziale
eval_embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
eval_rouge = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)
print("✅ Modelli di valutazione pronti.")

def calculate_deterministic_score(generated, truth, keywords=None):
    """
    Calcola un punteggio 0-1 basato su:
    1. Similarità Semantica (Cosine Similarity) - Peso 50%
    2. Keyword Matching (Presenza parole chiave) - Peso 30%
    3. ROUGE-L (Struttura sintattica) - Peso 20%
    """
    if not generated or not truth: 
        return 0.0, 0.0, 0.0, 0.0

    # A. Semantic Similarity
    e1 = eval_embedder.encode(truth, convert_to_tensor=True)
    e2 = eval_embedder.encode(generated, convert_to_tensor=True)
    sem_score = util.cos_sim(e1, e2).item()
    sem_score = max(0.0, sem_score) # Evitiamo negativi

    # B. Keyword Match
    kw_score = 0.0
    if keywords:
        # Conta quante keyword sono presenti nella risposta (case-insensitive)
        hits = sum(1 for k in keywords if k.lower() in generated.lower())
        kw_score = hits / len(keywords)
    else:
        # Se non ci sono keyword definite, usiamo il sem_score come proxy
        kw_score = sem_score 

    # C. ROUGE-L
    r_score = eval_rouge.score(truth, generated)['rougeL'].fmeasure

    # D. VOTO FINALE PONDERATO
    final_score = (sem_score * 0.5) + (kw_score * 0.3) + (r_score * 0.2)
    
    return round(final_score, 4), round(sem_score, 4), round(kw_score, 4), round(r_score, 4)

# ---------------------------------------------------------
# 2. CONFIGURAZIONE BENCHMARK
# ---------------------------------------------------------
PROJECT_ID = 1

PROVIDERS = {
    "agent_rag": "http://127.0.0.1:8906", 
    "naive_rag": "http://127.0.0.1:8907"  
}

MODELS = [
    'qwen2.5:7b', 
    'deepseek-v3.1:671b-cloud', 
    'gpt-oss:20b-cloud'
]

# DATASET CON KEYWORDS
# Le keywords aiutano a capire se il modello ha "centrato" i nomi propri o i dati esatti
QUESTIONS = [
    {
        "text": "Cosa decide il Tribunale Amministrativo Regionale (TAR) della Liguria in merito a Sanremo?", 
        "type": "general_summary",
        "ground_truth": "Il TAR della Liguria ha deciso che il comune di Sanremo non poteva nominare direttamente la Rai come emittente ufficiale del Festival.",
        "keywords": ["TAR", "Liguria", "Rai", "comune", "Sanremo", "emittente"]
    },
    {
        "text": "Quale cantante porta la canzone 'Tu mi piaci tanto' a Sanremo secondo i documenti?", 
        "type": "specific_lookup",
        "ground_truth": "Sayf porta la canzone 'Tu mi piaci tanto'.",
        "keywords": ["Sayf", "Tu mi piaci tanto"]
    },
    {
        "text": "Quali sono gli organi dello stato secondo i documenti?", 
        "type": "general_summary",
        "ground_truth": "Gli organi dello stato sono il Parlamento, il Governo, il Presidente della Repubblica e la Magistratura.",
        "keywords": ["Parlamento", "Governo", "Presidente", "Magistratura"]
    },
]

# ---------------------------------------------------------
# 3. ESECUZIONE TEST
# ---------------------------------------------------------
results = []
timestamp = datetime.now().strftime("%Y%m%d_%H%M")
output_file = f"tesi_benchmark_scored_{timestamp}.csv"

print(f"\n🚀 AVVIO BENCHMARK CON SCORING AUTOMATICO")
print("-" * 60)

for model in MODELS:
    print(f"\n🔵 MODEL: {model.upper()}")
    
    for q_item in QUESTIONS:
        q_text = q_item["text"]
        q_type = q_item["type"]
        q_truth = q_item.get("ground_truth", "")
        q_kws = q_item.get("keywords", [])
        
        for prov_name, base_url in PROVIDERS.items():
            print(f"   👉 {prov_name} [{q_type}]...")
            
            payload = {
                "provider": "benchmark", 
                "project_id": PROJECT_ID,
                "question": q_text,
                "model": model, 
                "history": [] 
            }
            
            start_time = time.time()
            data = {}
            error_msg = ""
            answer_full = ""
            
            try:
                resp = requests.post(f"{base_url}/query", json=payload, timeout=240)
                resp.raise_for_status()
                data = resp.json()
                answer_full = data.get("answer", "").replace("\n", " ")
                
            except Exception as e:
                error_msg = str(e)
                print(f"      ❌ ERRORE: {e}")

            total_time = time.time() - start_time
            bench = data.get("benchmark", {})

            # --- CALCOLO ACCURATEZZA ---
            final_sc, sem_sc, kw_sc, rouge_sc = 0.0, 0.0, 0.0, 0.0
            if answer_full and not error_msg:
                final_sc, sem_sc, kw_sc, rouge_sc = calculate_deterministic_score(
                    answer_full, q_truth, q_kws
                )
                print(f"      📊 Score: {final_sc} (Sem: {sem_sc}, KW: {kw_sc})")

            # --- SALVATAGGIO ---
            row = {
                "Model": model,
                "Provider": prov_name,
                "Question_Type": q_type,
                "Question": q_text,
                "Ground_Truth": q_truth,
                
                # METRICHE DI QUALITÀ (NUOVE)
                "Accuracy_Score": final_sc,      # Il voto finale (0-1)
                "Semantic_Similarity": sem_sc,   # Quanto il concetto è simile
                "Keyword_Hit_Rate": kw_sc,       # Percentuale parole chiave trovate
                "ROUGE_L": rouge_sc,             # Similarità strutturale
                
                # Metriche Performance
                "Total_Time_sec": round(bench.get("total_latency_sec", total_time), 4),
                "Routing_Time_sec": bench.get("routing_latency_sec", 0),
                "Retrieval_Time_sec": bench.get("retrieval_latency_sec", 0),
                "Gen_Time_sec": bench.get("generation_latency_sec", 0),
                
                "RAM_Usage_MB": bench.get("ram_usage_mb", 0),
                "Tokens_In": bench.get("input_tokens", 0),
                "Tokens_Out": bench.get("output_tokens", 0),
                
                "Pipeline": data.get("pipeline", "n/a"),
                "Sources_Count": len(data.get("sources", [])),
                "Error": error_msg,
                "Answer_Full": answer_full
            }
            results.append(row)

# ---------------------------------------------------------
# 4. EXPORT
# ---------------------------------------------------------
df = pd.DataFrame(results)
df.to_csv(output_file, index=False)

print("\n" + "="*60)
print(f"✅ BENCHMARK COMPLETATO E VALUTATO!")
print(f"📄 Dati salvati in: {output_file}")
print("="*60)