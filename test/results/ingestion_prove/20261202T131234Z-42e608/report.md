# Resoconto ingestion `20261202T131234Z-42e608`

Log: `/data/projects/901/ingestion_logs/20261202T131234Z-42e608.jsonl` — copiato in `events.jsonl`.

## Configurazione

| Parametro | Valore |
|---|---|
| `ingestion_profile` | `docling-structure-v5-merged-osdguard-adaptive-ocr-c1000-o200-docling2.125.0` |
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
| Chunk totali | 330 |
| Tempo ingestion testuale (Docling + chunking) | 3 min 31 s |
| Tempo medio per pagina (PDF) | 4,80 s |
| Embedding E5 | 24.0 s |
| Pagine visuali + CLIP | 4.2 s |
| Totale preparazione | 3 min 59 s |
| CPU media del motore | 327,1 % |
| Picco RAM campionato (motore) | 3.235,4 MB |
| Finestre Docling non riuscite | 0 su 6 |

Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.

## Tempo per fase di Docling (somma su tutti i PDF)

| Fase | Secondi | Quota |
|---|---:|---:|
| OCR (Tesseract) | 114,8 | 51,6 % |
| Tabelle (TableFormer) | 63,3 | 28,5 % |
| Layout (modello Heron) | 36,3 | 16,3 % |
| Assemblaggio documento | 4,8 | 2,2 % |
| Lettura PDF | 2,3 | 1,0 % |
| Post-elaborazione layout | 0,6 | 0,3 % |
| Ordine di lettura | 0,3 | 0,2 % |
| Assemblaggio pagine | 0,0 | 0,0 % |
| Arricchimento | 0,0 | 0,0 % |
| *Totale pipeline Docling (misurato)* | 199,6 | |

Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.

## Per documento

| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Sospetti | Picco RAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf | 16 | 2 min 55 s | 10,91 | 0 | 2 | 1 | 183 | 419 | 0 | 2.510,6 |
| 08_UniBS_Regolamento_didattico_2026.pdf | 28 | 36.6 s | 1,31 | 0 | 0 | 28 | 147 | 788 | 0 | 2.832,7 |

## Chunk per tipo

| Tipo | Chunk |
|---|---:|
| text | 321 |
| table | 8 |
| figure | 1 |

*OCR pag.* = pagine il cui testo è stato sostituito dall'OCR adattivo; *Sospetti* = chunk testuali con almeno 25 parole ma meno del 4 % di parole funzionali (indicatore di testo illeggibile, non una misura esatta).

## Elementi Docling non indicizzati come testo

| Elemento | Quantità |
|---|---:|
| repeated_figure | 28 |
| formula_without_text | 3 |
