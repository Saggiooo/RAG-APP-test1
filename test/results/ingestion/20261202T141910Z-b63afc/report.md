# Resoconto ingestion `20261202T141910Z-b63afc`

Log: `/data/projects/2/ingestion_logs/20261202T141910Z-b63afc.jsonl` — copiato in `events.jsonl`.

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
| Documenti elaborati | 11 (falliti: 0, fallback PDFium: 0) |
| Pagine PDF | 1.467 |
| Chunk totali | 7.181 |
| Tempo ingestion testuale (Docling + chunking) | - |
| Tempo medio per pagina (PDF) | 3,38 s |
| Embedding E5 | - |
| Pagine visuali + CLIP | - |
| Totale preparazione | - |
| CPU media del motore | - % |
| Picco RAM campionato (motore) | - MB |
| Finestre Docling non riuscite | 0 su 221 |

Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.

## Tempo per fase di Docling (somma su tutti i PDF)

| Fase | Secondi | Quota |
|---|---:|---:|
| OCR (Tesseract) | 2.866,2 | 48,2 % |
| Tabelle (TableFormer) | 1.693,6 | 28,5 % |
| Layout (modello Heron) | 1.190,0 | 20,0 % |
| Assemblaggio documento | 132,1 | 2,2 % |
| Lettura PDF | 47,2 | 0,8 % |
| Post-elaborazione layout | 7,6 | 0,1 % |
| Ordine di lettura | 3,4 | 0,1 % |
| Assemblaggio pagine | 0,3 | 0,0 % |
| Arricchimento | 0,1 | 0,0 % |
| *Totale pipeline Docling (misurato)* | 4.593,7 | |

Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.

## Per documento

| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Sospetti | Picco RAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| esterni/01_ISTAT_Rapporto_annuale_2025.pdf | 242 | 11 min 40 s | 2,89 | 2 | 52 | 206 | 1.294 | 710,5 | 0 | 2.656,8 |
| esterni/02_BancaItalia_Relazione_annuale_2025.pdf | 228 | 13 min 07 s | 3,45 | 3 | 30 | 127 | 1.110 | 709,0 | 0 | 5.658,1 |
| esterni/03_Costituzione_Repubblica_Italiana.pdf | 72 | 2 min 44 s | 2,27 | 1 | 2 | 5 | 227 | 335 | 0 | 2.851,1 |
| esterni/04_AI_Act_Regolamento_UE_2024_1689.pdf | 144 | 2 min 12 s | 0,92 | 0 | 1 | 1 | 951 | 818 | 0 | 3.029,4 |
| esterni/05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf | 16 | 2 min 48 s | 10,52 | 0 | 2 | 1 | 177 | 416 | 0 | 3.044,9 |
| esterni/06_AgID_Linee_guida_open_data.pdf | 148 | 6 min 55 s | 2,81 | 4 | 27 | 29 | 548 | 686,0 | 3 | 3.083,7 |
| esterni/07_CREA_Linee_guida_sana_alimentazione_2018.pdf | 231 | 20 min 05 s | 5,21 | 3 | 43 | 15 | 1.264 | 779,5 | 0 | 3.483,6 |
| esterni/08_UniBS_Regolamento_didattico_2026.pdf | 28 | 33.3 s | 1,19 | 0 | 0 | 28 | 147 | 788 | 0 | 3.118,0 |
| esterni/09_LazioDisco_Bando_DSU_2026_27.pdf | 72 | 3 min 01 s | 2,52 | 2 | 18 | 37 | 347 | 575 | 0 | 3.179,9 |
| esterni/10_INPS_Libretto_Giovani.pdf | 49 | 1 min 01 s | 1,25 | 3 | 1 | 45 | 118 | 214,5 | 0 | 3.024,2 |
| esterni/11_Piacenza_Piano_protezione_civile_2024.pdf | 237 | 18 min 34 s | 4,70 | 8 | 219 | 612 | 998 | 326,0 | 0 | 3.166,6 |

*OCR pag.* = pagine il cui testo è stato sostituito dall'OCR adattivo; *Sospetti* = chunk testuali con almeno 25 parole ma meno del 4 % di parole funzionali (indicatore di testo illeggibile, non una misura esatta).

## Elementi Docling non indicizzati come testo

| Elemento | Quantità |
|---|---:|
| caption_of_table_or_figure | 242 |
| repeated_figure | 34 |
| formula_without_text | 10 |

## Chunk sospetti (primi 20)

| Documento | Pag. | Parole funzionali | Anteprima |
|---|---:|---:|---|
| esterni/06_AgID_Linee_guida_open_data.pdf | 8 | 0.031 | Introduzione  3 https://eur-lex.europa.eu/legal-content/IT/TXT/PDF/?uri=CELEX:52020DC0066& |
| esterni/06_AgID_Linee_guida_open_data.pdf | 80 | 0.0 | Raccomandazione 8: dlgs36-2006/opendata/req/organization/quality  41 https://www.agid.gov. |
| esterni/06_AgID_Linee_guida_open_data.pdf | 139 | 0.028 | 2.5.5 SAFE (Standard Archive Format for Europe)  70 https://www.w3.org/TR/2018/SPSD-xhtml- |

**Attenzione: il log non contiene `run_end` (preparazione interrotta o ancora in corso).**
