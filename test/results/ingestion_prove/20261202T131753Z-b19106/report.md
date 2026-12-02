# Resoconto ingestion `20261202T131753Z-b19106`

Log: `/data/projects/902/ingestion_logs/20261202T131753Z-b19106.jsonl` — copiato in `events.jsonl`.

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
| Documenti elaborati | 20 (falliti: 0, fallback PDFium: 0) |
| Pagine PDF | 200 |
| Chunk totali | 980 |
| Tempo ingestion testuale (Docling + chunking) | 10 min 17 s |
| Tempo medio per pagina (PDF) | 3,09 s |
| Embedding E5 | 1 min 06 s |
| Pagine visuali + CLIP | 19.0 s |
| Totale preparazione | 11 min 43 s |
| CPU media del motore | 349,9 % |
| Picco RAM campionato (motore) | 4.353,6 MB |
| Finestre Docling non riuscite | 0 su 40 |

Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.

## Tempo per fase di Docling (somma su tutti i PDF)

| Fase | Secondi | Quota |
|---|---:|---:|
| OCR (Tesseract) | 339,2 | 45,0 % |
| Tabelle (TableFormer) | 222,5 | 29,5 % |
| Layout (modello Heron) | 168,1 | 22,3 % |
| Assemblaggio documento | 15,3 | 2,0 % |
| Lettura PDF | 6,6 | 0,9 % |
| Post-elaborazione layout | 1,2 | 0,2 % |
| Ordine di lettura | 0,7 | 0,1 % |
| Assemblaggio pagine | 0,1 | 0,0 % |
| Arricchimento | 0,0 | 0,0 % |
| *Totale pipeline Docling (misurato)* | 572,1 | |

Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.

## Per documento

| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Sospetti | Picco RAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| esterni/01_ISTAT_Rapporto_annuale_2025.pdf | 10 | 39.8 s | 3,98 | 0 | 2 | 10 | 60 | 624,5 | 0 | 1.859,4 |
| esterni/02_BancaItalia_Relazione_annuale_2025.pdf | 10 | 37.6 s | 3,77 | 0 | 2 | 6 | 56 | 703,0 | 0 | 2.139,1 |
| esterni/03_Costituzione_Repubblica_Italiana.pdf | 10 | 24.2 s | 2,42 | 0 | 0 | 0 | 36 | 412,0 | 0 | 2.266,7 |
| esterni/04_AI_Act_Regolamento_UE_2024_1689.pdf | 10 | 9.2 s | 0,92 | 0 | 0 | 0 | 59 | 753 | 0 | 2.319,8 |
| esterni/05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf | 10 | 1 min 09 s | 6,86 | 0 | 0 | 0 | 114 | 407,0 | 0 | 2.600,4 |
| esterni/06_AgID_Linee_guida_open_data.pdf | 10 | 15.6 s | 1,56 | 0 | 0 | 2 | 41 | 649 | 0 | 2.540,8 |
| esterni/07_CREA_Linee_guida_sana_alimentazione_2018.pdf | 10 | 50.6 s | 5,06 | 0 | 2 | 0 | 57 | 779 | 0 | 2.412,3 |
| esterni/08_UniBS_Regolamento_didattico_2026.pdf | 10 | 12.9 s | 1,29 | 0 | 0 | 10 | 55 | 812 | 0 | 2.470,1 |
| esterni/09_LazioDisco_Bando_DSU_2026_27.pdf | 10 | 18.7 s | 1,87 | 0 | 2 | 0 | 50 | 679,5 | 0 | 2.574,0 |
| esterni/10_INPS_Libretto_Giovani.pdf | 10 | 12.6 s | 1,26 | 0 | 0 | 10 | 23 | 289 | 0 | 2.548,2 |
| esterni/11_Piacenza_Piano_protezione_civile_2024.pdf | 10 | 46.5 s | 4,65 | 0 | 8 | 20 | 55 | 415 | 0 | 2.607,0 |
| esterni/12_LibreOffice_Guida_Writer_3.6.pdf | 10 | 22.5 s | 2,25 | 1 | 2 | 10 | 42 | 438,0 | 0 | 4.261,7 |
| esterni/13_UE_Europa_in_12_lezioni_2017.pdf | 10 | 12.9 s | 1,29 | 0 | 0 | 3 | 35 | 684 | 0 | 2.988,2 |
| sintetici/01_Manuale_Ardesia_PRO.pdf | 10 | 52.0 s | 5,20 | 0 | 12 | 0 | 51 | 426 | 0 | 2.819,0 |
| sintetici/02_Regolamento_Impianti_Sportivi_Valdoria.pdf | 10 | 12.7 s | 1,27 | 0 | 0 | 10 | 46 | 418,0 | 0 | 2.746,4 |
| sintetici/03_Bilancio_Sostenibilita_Verdeluce_2025.pdf | 10 | 35.8 s | 3,58 | 0 | 8 | 6 | 39 | 387 | 0 | 2.758,9 |
| sintetici/04_Legge_Regionale_Foreste_Ausonia.pdf | 10 | 22.3 s | 2,23 | 0 | 3 | 0 | 43 | 499 | 0 | 2.696,1 |
| sintetici/05_Articolo_Isole_di_Calore_Castelmare.pdf | 10 | 55.1 s | 5,51 | 0 | 6 | 5 | 44 | 614,0 | 0 | 2.649,5 |
| sintetici/06_Contratto_SaaS_Quadrante_Nordica.pdf | 10 | 22.7 s | 2,27 | 0 | 5 | 0 | 42 | 602,5 | 0 | 2.554,0 |
| sintetici/07_Piano_Emergenza_Scuola_Le_Querce.pdf | 10 | 45.0 s | 4,50 | 1 | 7 | 19 | 32 | 423,5 | 0 | 2.733,0 |

## Chunk per tipo

| Tipo | Chunk |
|---|---:|
| text | 843 |
| table | 80 |
| figure | 43 |
| footnote | 12 |
| ocr | 2 |

*OCR pag.* = pagine il cui testo è stato sostituito dall'OCR adattivo; *Sospetti* = chunk testuali con almeno 25 parole ma meno del 4 % di parole funzionali (indicatore di testo illeggibile, non una misura esatta).

## Elementi Docling non indicizzati come testo

| Elemento | Quantità |
|---|---:|
| caption_of_table_or_figure | 37 |
| repeated_figure | 20 |
| formula_without_text | 6 |
