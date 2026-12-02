import requests
import pandas as pd
import time
from datetime import datetime

# ---------------------------------------------------------
# CONFIGURAZIONE DEL BENCHMARK
# ---------------------------------------------------------
PROJECT_ID = 1

# I due "Concorrenti" (Assicurati che le porte siano giuste)
PROVIDERS = {
    "agent_rag": "http://127.0.0.1:8906", 
    "naive_rag":   "http://127.0.0.1:8907"  
}

# I Modelli da testare
MODELS = [
    'qwen2.5:7b', 
    'deepseek-v3.1:671b-cloud', 
    'gpt-oss:20b-cloud'
]

# Il Dataset di domande (Cerca di coprire tutti i casi d'uso)
QUESTIONS = [
    {
        "text": "cosa decide il Tribunale Amministrativo Regionale (TAR) della Liguria in merito a Sanremo?", 
        "type": "general_summary"
    },
    {
        "text": "Quale cantante porta la canzone 'Tu mi piaci tanto' a Sanremo secondo i documenti?", 
        "type": "specific_lookup"
    },
    {
        "text": "Quali sono gli organi dello stato secondo i documenti?", 
        "type": "general_summary"
    },
]

# ---------------------------------------------------------
# MOTORE DI TEST
# ---------------------------------------------------------
results = []
timestamp = datetime.now().strftime("%Y%m%d_%H%M")
output_file = f"tesi_benchmark_full_{timestamp}.csv"

print(f"🚀 AVVIO BENCHMARK COMPLETO")
print(f"🤖 Modelli: {MODELS}")
print(f"🏢 Providers: {list(PROVIDERS.keys())}")
print("-" * 60)

for model in MODELS:
    print(f"\n🔵 TESTING MODEL: {model.upper()}")
    
    for q_item in QUESTIONS:
        q_text = q_item["text"]
        q_type = q_item["type"]
        
        for prov_name, base_url in PROVIDERS.items():
            print(f"   👉 {prov_name} [{q_type}]...")
            
            payload = {
                "provider": "benchmark", 
                "project_id": PROJECT_ID,
                "question": q_text,
                "model": model, # Passiamo il modello corrente del ciclo
                "history": [] 
            }
            
            # Variabili per tracciare il risultato
            start_time = time.time()
            data = {}
            error_msg = ""
            status_code = 0
            
            try:
                # Chiamata API
                resp = requests.post(f"{base_url}/query", json=payload, timeout=240) # Timeout alto per Cloud
                status_code = resp.status_code
                resp.raise_for_status()
                data = resp.json()
                
            except Exception as e:
                error_msg = str(e)
                print(f"      ❌ ERRORE: {e}")

            total_time = time.time() - start_time
            bench = data.get("benchmark", {})

            # Raccolta Metriche per CSV
            row = {
                "Model": model,
                "Provider": prov_name,
                "Question_Type": q_type,
                "Question": q_text,
                "Success": 1 if not error_msg else 0,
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
                "Answer_Preview": data.get("answer", "").replace("\n", " ") # Anteprima per controllo rapido
            }
            results.append(row)

# ---------------------------------------------------------
# SALVATAGGIO
# ---------------------------------------------------------
df = pd.DataFrame(results)
df.to_csv(output_file, index=False)

print("\n" + "="*60)
print(f"✅ BENCHMARK COMPLETATO! Dati salvati in: {output_file}")
print("="*60)