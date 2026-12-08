# Bozza domande — 08_UniBS_Regolamento_didattico_2026.pdf

Documento: `esterni/08_UniBS_Regolamento_didattico_2026.pdf` (28 pagine, testo digitale).
Letto da Claude sul testo completo e controllato sulle immagini delle pagine; **non** tramite le pipeline.

**Cosa contiene / limiti:** regolamento in 36 articoli, solo testo. Non ha tabelle vere (l'indice di pagina 1 è indicizzato come testo) né grafici: l'unica immagine è il logo. Quindi da questo documento **niente domande `table` né `visual`**: arriveranno da ISTAT, Banca d'Italia, CREA, sintetici ecc.

Controllo fatto da Claude per ogni candidata: la risposta è nella pagina indicata (immagine del PDF) **e** in un chunk indicizzato della stessa pagina → nessun problema di parsing.

Proposte 9, obiettivo tenerne **5–6**.

## Come rivedere

Per ogni domanda compila le due righe in fondo:
- **Esito:** scrivi `ok`, `scarta` oppure `correggi: …` (cosa cambiare nella risposta/pagina).
- **Tua formulazione:** riscrivi la domanda **con parole tue**, come la faresti davvero a un assistente (anche informale, anche con errori di battitura veri). È il punto più importante: le domande scritte da un LLM ricalcano il testo e favoriscono BM25. Se lasci vuoto, tengo la bozza ma la segno `origin = llm_draft`.

---

### u01 · fact
**Bozza:** Quante ore di lavoro vale, di norma, un credito formativo universitario?
**Risposta attesa:** 25 ore di impegno complessivo (variabili entro il 20 % solo se la normativa lo consente).
**Pagine:** 8 (Art. 10, c. 2); la stessa cifra compare anche nelle definizioni a pagina 2.
**Citazione (p. 8):** "A ciascun credito formativo universitario corrispondono 25 ore di impegno complessivo"
**Nota:** domanda facile, risposta in due punti del documento → `gold_pages` = 2 e 8.

- **Esito:**
- **Tua formulazione:**

### u02 · exact
**Bozza:** Qual è il voto minimo per superare l'esame di laurea?
**Risposta attesa:** 66/110 (sessantasei centodecimi).
**Pagina:** 23 (Art. 27, c. 3)
**Citazione:** "L'esame è superato con il conseguimento di almeno sessantasei centodecimi."
**Nota:** il numero nel testo è in lettere: una domanda con "66" mette alla prova il recupero lessicale (BM25 non trova "66").

- **Esito:**
- **Tua formulazione:**

### u03 · exact
**Bozza:** Quanti esami può prevedere al massimo un corso di laurea triennale?
**Risposta attesa:** 20 esami di profitto (12 per la magistrale biennale, 30 o 36 per la magistrale a ciclo unico).
**Pagina:** 20 (Art. 25, c. 5)
**Citazione:** "In ciascun corso di laurea non possono essere previsti in totale più di 20 esami di profitto"

- **Esito:**
- **Tua formulazione:**

### u04 · fact
**Bozza:** Quanto dura di solito un periodo di studio all'estero?
**Risposta attesa:** Di norma tra 2 e 12 mesi.
**Pagina:** 23 (Art. 28, c. 2)
**Citazione:** "I periodi di studio all'estero hanno di norma una durata compresa tra 2 e 12 mesi."

- **Esito:**
- **Tua formulazione:**

### u05 · fact
**Bozza:** Da quante persone deve essere composta come minimo la commissione di laurea magistrale?
**Risposta attesa:** Almeno 5 membri (per la laurea triennale almeno 3), salvo le lauree abilitanti.
**Pagina:** 22 (Art. 27, c. 2)
**Citazione:** "le commissioni per gli esami di laurea magistrale sono composte da non meno di cinque membri"
**Nota:** stessa frase contiene il valore per la triennale (3): buona per vedere se il sistema confonde i due numeri.

- **Esito:**
- **Tua formulazione:**

### u06 · multihop
**Bozza:** Per finire una magistrale di due anni quanti crediti servono, e quanti esami al massimo può avere il percorso?
**Risposta attesa:** 120 CFU e al massimo 12 esami di profitto.
**Pagine:** 6 (Art. 5, c. 7: 120 CFU) e 20 (Art. 25, c. 5: 12 esami)
**Citazioni:** p. 6 "per il conseguimento del titolo è necessario avere acquisito 120 CFU"; p. 20 "in ciascun corso di laurea magistrale biennale non possono essere previsti in totale più di 12 esami di profitto"
**Nota:** le due informazioni sono in articoli e pagine diverse: serve recuperare due chunk.

- **Esito:**
- **Tua formulazione:**

### u07 · multihop
**Bozza:** L'anno accademico coincide con il periodo delle lezioni?
**Risposta attesa:** No. L'anno accademico va dal 1° novembre al 31 ottobre, mentre le lezioni si svolgono di norma tra settembre e giugno.
**Pagine:** 2 (Art. 1, definizione di anno accademico) e 19 (Art. 23, c. 2)
**Citazioni:** p. 2 "L'anno accademico inizia il 1° novembre di ciascun anno e termina il 31 ottobre dell'anno successivo"; p. 19 "è stabilito, di norma, per ciascun anno accademico, tra il mese di settembre e quello di giugno"
**Nota:** domanda di confronto dentro lo stesso documento; la risposta va costruita, non copiata.

- **Esito:**
- **Tua formulazione:**

### u08 · fact
**Bozza:** Posso iscrivermi a due dottorati di ricerca nello stesso momento?
**Risposta attesa:** No, la doppia iscrizione contemporanea a due corsi di dottorato non è consentita.
**Pagina:** 26 (Art. 31)
**Citazione:** "Non è consentita la doppia iscrizione contemporanea a: - due corsi di dottorato;"
**Nota:** risposta negativa ma presente nel testo (`answerable = true`): diversa da una domanda senza risposta.

- **Esito:**
- **Tua formulazione:**

### u09 · exact
**Bozza:** Con quale decreto e in che data è stato emanato il regolamento didattico di Brescia?
**Risposta attesa:** Decreto Rettorale n. 18 del 13/01/2026.
**Pagina:** 1 (frontespizio)
**Citazione:** "Emanato con Decreto Rettorale n. 18 del 13/01/2026"
**Nota:** il dato è solo sul frontespizio, in un chunk insieme all'indice.

- **Esito:**
- **Tua formulazione:**

---

Distribuzione proposta: fact 4 (u01, u04, u05, u08), exact 3 (u02, u03, u09), multihop 2 (u06, u07).
