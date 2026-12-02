# Resoconto ingestion `20261202T130452Z-aede8d`

Log: `/data/projects/901/ingestion_logs/20261202T130452Z-aede8d.jsonl` — copiato in `events.jsonl`.

## Configurazione

| Parametro | Valore |
|---|---|
| `ingestion_profile` | `docling-structure-v4-merged-adaptive-ocr-c1000-o200-docling2.125.0` |
| `pdf_parser` | `docling` |
| `docling_version` | `2.125.0` |
| `docling_page_window` | `8` |
| `chunk_size` | `1000` |
| `chunk_overlap` | `200` |
| `embedding_model` | `intfloat/multilingual-e5-small` |
| `embedding_model_revision` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` |
| `visual_embedding_model` | `sentence-transformers/clip-ViT-B-32` |
| `visual_model_revision` | `327ab6726d33c0e22f920c83f2ff9e4bd38ca37f` |
| `visual_render_scale` | `1.5` |
| `visual_artifact_version` | `visual-elements-v2` |
| host | Linux-7.0.12-linuxkit-aarch64-with-glibc2.41 · 10 CPU · 7.834 MB RAM · torch 10 thread |

## Totali

| Misura | Valore |
|---|---|
| Documenti elaborati | 2 (falliti: 0, fallback PDFium: 0) |
| Pagine PDF | 44 |
| Chunk totali | 348 |
| Tempo ingestion testuale (Docling + chunking) | 3 min 39 s |
| Tempo medio per pagina (PDF) | 4,97 s |
| Embedding E5 | 28.3 s |
| Pagine visuali + CLIP | 5.1 s |
| Totale preparazione | 4 min 12 s |
| CPU media del motore | 328,6 % |
| Picco RAM campionato (motore) | 3.171,7 MB |
| Finestre Docling non riuscite | 0 su 6 |

Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.

## Tempo per fase di Docling (somma su tutti i PDF)

| Fase | Secondi | Quota |
|---|---:|---:|
| OCR (Tesseract) | 127,3 | 55,0 % |
| Tabelle (TableFormer) | 60,5 | 26,1 % |
| Layout (modello Heron) | 35,9 | 15,5 % |
| Assemblaggio documento | 4,5 | 2,0 % |
| Lettura PDF | 2,2 | 0,9 % |
| Post-elaborazione layout | 0,6 | 0,3 % |
| Ordine di lettura | 0,3 | 0,1 % |
| Assemblaggio pagine | 0,0 | 0,0 % |
| Arricchimento | 0,0 | 0,0 % |
| *Totale pipeline Docling (misurato)* | 208,7 | |

Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.

## Per documento

| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Picco RAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf | 16 | 3 min 04 s | 11,51 | 0 | 0 | 1 | 173 | 397 | 2.500,9 |
| 08_UniBS_Regolamento_didattico_2026.pdf | 28 | 34.5 s | 1,23 | 0 | 0 | 28 | 175 | 708 | 2.576,7 |

## Chunk per tipo

| Tipo | Chunk |
|---|---:|
| text | 319 |
| figure | 29 |
