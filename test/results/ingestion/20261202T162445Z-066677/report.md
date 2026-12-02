# Resoconto ingestion `20261202T162445Z-066677`

Log: `/data/projects/2/ingestion_logs/20261202T162445Z-066677.jsonl` — copiato in `events.jsonl`.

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
| Documenti elaborati | 9 (falliti: 0, fallback PDFium: 0) |
| Pagine PDF | 746 |
| Chunk totali | 3.138 |
| Tempo ingestion testuale (Docling + chunking) | 35 min 12 s |
| Tempo medio per pagina (PDF) | 2,83 s |
| Embedding E5 | 11 min 09 s |
| Pagine visuali + CLIP | 3 min 52 s |
| Totale preparazione | 50 min 13 s |
| CPU media del motore | 364,1 % |
| Picco RAM campionato (motore) | 7.154,9 MB |
| Finestre Docling non riuscite | 0 su 97 |

Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.

## Tempo per fase di Docling (somma su tutti i PDF)

| Fase | Secondi | Quota |
|---|---:|---:|
| OCR (Tesseract) | 1.009,7 | 44,5 % |
| Layout (modello Heron) | 635,8 | 28,0 % |
| Tabelle (TableFormer) | 511,4 | 22,5 % |
| Assemblaggio documento | 76,6 | 3,4 % |
| Lettura PDF | 27,4 | 1,2 % |
| Post-elaborazione layout | 6,4 | 0,3 % |
| Ordine di lettura | 2,2 | 0,1 % |
| Assemblaggio pagine | 0,2 | 0,0 % |
| Arricchimento | 0,1 | 0,0 % |
| *Totale pipeline Docling (misurato)* | 1.761,9 | |

Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.

## Per documento

| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Sospetti | Picco RAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| esterni/12_LibreOffice_Guida_Writer_3.6.pdf | 515 | 25 min 35 s | 2,98 | 22 | 109 | 620 | 2.291 | 476 | 0 | 7.686,6 |
| esterni/13_UE_Europa_in_12_lezioni_2017.pdf | 116 | 2 min 57 s | 1,53 | 2 | 5 | 75 | 392 | 486,5 | 0 | 2.177,3 |
| sintetici/01_Manuale_Ardesia_PRO.pdf | 15 | 1 min 23 s | 5,53 | 1 | 18 | 0 | 70 | 415,5 | 0 | 2.083,3 |
| sintetici/02_Regolamento_Impianti_Sportivi_Valdoria.pdf | 18 | 41.5 s | 2,31 | 1 | 4 | 18 | 63 | 486 | 0 | 2.147,8 |
| sintetici/03_Bilancio_Sostenibilita_Verdeluce_2025.pdf | 18 | 57.8 s | 3,21 | 0 | 12 | 9 | 68 | 362,5 | 0 | 2.190,6 |
| sintetici/04_Legge_Regionale_Foreste_Ausonia.pdf | 15 | 29.4 s | 1,96 | 0 | 4 | 0 | 69 | 459 | 0 | 2.065,9 |
| sintetici/05_Articolo_Isole_di_Calore_Castelmare.pdf | 15 | 1 min 12 s | 4,81 | 0 | 9 | 6 | 65 | 609 | 0 | 2.127,6 |
| sintetici/06_Contratto_SaaS_Quadrante_Nordica.pdf | 16 | 31.1 s | 1,94 | 0 | 8 | 0 | 60 | 614,5 | 0 | 2.222,3 |
| sintetici/07_Piano_Emergenza_Scuola_Le_Querce.pdf | 18 | 1 min 25 s | 4,71 | 1 | 18 | 31 | 60 | 418,0 | 0 | 2.148,8 |

## Chunk per tipo

| Tipo | Chunk |
|---|---:|
| text | 7.847 |
| table | 1.178 |
| figure | 922 |
| footnote | 280 |
| ocr | 92 |

*OCR pag.* = pagine il cui testo è stato sostituito dall'OCR adattivo; *Sospetti* = chunk testuali con almeno 25 parole ma meno del 4 % di parole funzionali (indicatore di testo illeggibile, non una misura esatta).

## Elementi Docling non indicizzati come testo

| Elemento | Quantità |
|---|---:|
| caption_of_table_or_figure | 488 |
| repeated_figure | 57 |
| formula_without_text | 3 |
