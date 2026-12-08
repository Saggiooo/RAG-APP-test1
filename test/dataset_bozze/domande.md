# Le 100 domande del dataset

Le domande `visual` hanno la risposta **solo** nell'immagine (controllato che non sia nel testo estratto); per le altre la risposta è nel testo/tabelle indicizzati.

Distribuzione: 76 domande su un solo documento (fact 24, exact 12, multihop 13, table 13, visual 14), 12 `compare` tra due documenti e 12 `unanswerable` senza risposta nel corpus: 100 in tutto.

--SINTETICI/01_Manuale_Ardesia_PRO.pdf--

**S01-1** Quanti caffè all'ora fa la versione a tre gruppi della macchina, e quanto pesa?
- Tipo: table
- Risposta attesa: PRO 3G: 360 tazze/ora, peso netto 82 kg.
- Pagina: 6 (tabella "4. Dati tecnici")
- Fonte: righe "Produzione oraria espresso" e "Peso netto", colonna PRO 3G.
- Nota: la stessa tabella ha i valori del 2G (240 tazze/ora, 64 kg): il sistema deve scegliere la colonna giusta.

**S01-2** Ho l'acqua di rete a 25 °f e consumo circa 3 kg di caffè al giorno: ogni quanto devo rigenerare l'addolcitore?
- Tipo: table
- Risposta attesa: ogni 7 giorni.
- Pagina: 11 (tabella "9.3 Rigenerazione dell'addolcitore")
- Fonte: riga "20 - 30 °f", colonna "Consumo oltre 2 kg caffè/giorno".
- Nota: richiede di incrociare riga e colonna; nessuno dei due numeri della domanda compare nella tabella.

**S01-3** Sul display della macchina compare A09: cosa vuol dire e cosa devo fare?
- Tipo: exact
- Risposta attesa: pressione pompa bassa (sotto 6 bar durante l'erogazione); verificare la pressione di rete e il filtro in ingresso; non blocca la macchina.
- Pagina: 12 (tabella "11. Codici di allarme")
- Fonte: riga "A09 | Pressione pompa bassa | Pressione inferiore a 6 bar durante l'erogazione | Verificare la pressione di rete e il filtro in ingresso | No".

--SINTETICI/02_Regolamento_Impianti_Sportivi_Valdoria.pdf--

**S02-1** Quanto costa all'ora una corsia della piscina per una squadra amatoriale?
- Tipo: table
- Risposta attesa: 28 € all'ora.
- Pagina: 16 (Allegato B, tariffe orarie)
- Fonte: riga "Piscina - corsia singola", colonna "Attività amatoriale": € 28,00.

**S02-2** Se voglio rinunciare a delle ore che mi sono state assegnate, con quanto anticipo devo avvisare, e cosa succede se non lo faccio?
- Tipo: fact
- Risposta attesa: comunicazione scritta all'Ufficio Sport almeno 30 giorni prima; altrimenti si paga la tariffa di un mese di utilizzo delle fasce rinunciate.
- Pagina: 9 (Art. 20, cc. 1-2)
- Citazione: "deve darne comunicazione scritta all'Ufficio Sport con almeno trenta giorni di anticipo"

**S02-3** Che sconto hanno le attività per gli over 65, e vale anche per le prenotazioni occasionali?
- Tipo: exact
- Risposta attesa: riduzione del 20 %; vale solo per le concessioni stagionali, non per quelle occasionali (le riduzioni non sono cumulabili).
- Pagine: 9-10 (Art. 24, cc. 1-2)
- Citazione: "d) riduzione del 20% per l'attività rivolta agli ultrasessantacinquenni" / "Le riduzioni di cui al comma 1 si applicano esclusivamente alle concessioni stagionali."

--SINTETICI/03_Bilancio_Sostenibilita_Verdeluce_2025.pdf--

**S03-1** In quale anno, tra il 2021 e il 2025, i ricavi del gruppo sono cresciuti di più rispetto all'anno prima?
- Tipo: visual
- Risposta attesa: nel 2022: da circa 300 a circa 400 milioni di euro (+100 milioni circa); negli anni dopo gli aumenti sono più piccoli (circa +20, +30 e +60 milioni).
- Pagina: 16 (grafico "Ricavi ed EBITDA consolidati 2021-2025")
- Fonte: altezza delle barre; i ricavi 2021-2023 non sono scritti né nel testo né nella Tabella 9 (che riporta solo 2024-2025).
- Nota: si chiede un confronto tra barre, non un valore preciso: la risposta non dipende dalla lettura approssimata dell'asse.

**S03-2** Perché le emissioni della catena del valore sono aumentate mentre quelle dirette sono scese? Di quanto?
- Tipo: table
- Risposta attesa: Scope 3 +17,8 % tra 2023 e 2025 (da 182.400 a 214.900 t CO2e) per la crescita degli investimenti e l'impronta di moduli fotovoltaici e aerogeneratori acquistati; Scope 1 −19,5 % grazie all'elettrificazione del 62 % della flotta.
- Pagina: 9 (Tabella 4 e testo sotto)
- Nota: unisce tabella e spiegazione nel testo della stessa pagina.

**S03-3** Qual è stato il margine EBITDA nel 2025?
- Tipo: table
- Risposta attesa: 36,3 % (EBITDA 186 milioni su ricavi 512 milioni).
- Pagina: 16 (Tabella 9)
- Nota: **difetto di parsing**: nella tabella estratta le colonne sono slittate (i valori 2024 finiscono sotto "Var. %"). Caso utile per vedere se il modello legge male la tabella.

--SINTETICI/04_Legge_Regionale_Foreste_Ausonia.pdf--

**S04-1** Devo tagliare 3 ettari di bosco ceduo: mi serve un'autorizzazione o basta avvisare? E con quanto anticipo?
- Tipo: multihop
- Risposta attesa: non serve l'autorizzazione (richiesta solo oltre 5 ettari, per tagli a raso nelle fustaie, nei boschi di protezione o in difformità); basta la comunicazione telematica all'ente competente almeno 15 giorni prima dell'inizio dei lavori.
- Pagine: 4 (Art. 10, c. 1) e 5 (Art. 11, c. 1)
- Citazioni: "Sono soggetti ad autorizzazione dell'ente competente i tagli di superficie superiore a 5 ettari" / "previa comunicazione all'ente competente, da presentarsi in via telematica almeno quindici giorni prima"

**S04-2** Se trasformo un bosco e invece di rimboschire pago la compensazione, quanto pago come minimo al metro quadro?
- Tipo: exact
- Risposta attesa: almeno 1,50 € per metro quadrato, versati al Fondo forestale regionale.
- Pagina: 5 (Art. 12, cc. 2-3)
- Citazione: "non può essere inferiore a euro 1,50 per metro quadrato"

**S04-3** Dopo quanti anni si può tagliare un castagneto governato a ceduo, e quante piante bisogna lasciare per ettaro?
- Tipo: table
- Risposta attesa: turno minimo 12 anni; rilascio minimo di 40 matricine per ettaro.
- Pagina: 13 (Allegato D, turni minimi)
- Fonte: riga "Castagneti | Ceduo | 12 | 40".

--SINTETICI/05_Articolo_Isole_di_Calore_Castelmare.pdf--

**S05-1** Nelle notti di ondata di calore, di quanto sono più caldi i parchi urbani rispetto alla campagna?
- Tipo: visual
- Risposta attesa: circa 2,2 °C (contro 1,4 °C nella media delle notti estive).
- Pagina: 5 (Figura 2, intensità per classe LCZ)
- Fonte: barra rossa "LCZ A/B" del grafico; il testo riporta solo il valore medio di 1,4 °C, non quello durante le ondate.

**S05-2** Alle 14 quanto è più calda la strada asfaltata al sole rispetto a quella all'ombra degli alberi?
- Tipo: table
- Risposta attesa: circa 20 °C in più (54,8 °C contro 35,1 °C).
- Pagina: 7 (Tabella 4, termografia da drone)
- Nota: la differenza va calcolata dalle due righe.

**S05-3** Gli alberi piantati nel programma Castelmare Ombra hanno abbassato subito la temperatura?
- Tipo: fact
- Risposta attesa: no nel primo anno (estate 2024, −0,08 °C, non significativo); sì nel 2025 (−0,27 °C, significativo), fino a −0,46 °C dove si è anche tolto l'asfalto.
- Pagina: 7 (par. 4.5)
- Citazione: "Nell'estate 2025 l'effetto è invece risultato significativo (δ = -0,27 °C"

--SINTETICI/06_Contratto_SaaS_Quadrante_Nordica.pdf--

**S06-1** Se in un mese la piattaforma è disponibile solo il 99,2 % del tempo, quanto viene scontato al cliente?
- Tipo: multihop
- Risposta attesa: un credito del 10 % del canone mensile; con un canone annuo di 214.800 € (17.900 € al mese) sono circa 1.790 €. Le penali in un anno non possono superare il 15 % del canone annuo.
- Pagine: 12 (Allegato 2, tabella crediti di servizio) e 6 (Art. 10, c. 1 b; Art. 11, c. 2)
- Nota: serve combinare la soglia dell'allegato con il canone nell'articolo 10.

**S06-2** Quanto dura il contratto e come si fa a non rinnovarlo?
- Tipo: fact
- Risposta attesa: 60 mesi dal Go-Live; poi si rinnova tacitamente di 12 mesi in 12 mesi, salvo disdetta via PEC almeno 6 mesi prima della scadenza.
- Pagina: 4 (Art. 4, cc. 1-2)

**S06-3** Quanti utenti possono usare la piattaforma allo stesso tempo?
- Tipo: exact
- Risposta attesa: 350 utenti contemporanei, aumentabili a scaglioni di 25.
- Pagina: 4 (Art. 3, c. 3)

--SINTETICI/07_Piano_Emergenza_Scuola_Le_Querce.pdf--

**S07-1** Quanti estintori sono segnati sulla pianta del primo piano?
- Tipo: visual
- Risposta attesa: 3 (cerchi rossi lungo il corridoio: uno davanti alle aule 1D/2C, uno davanti all'aula 2D/biblioteca, uno davanti alla sala docenti).
- Pagina: 6 (pianta del piano primo)
- Fonte: simboli della pianta; l'OCR della figura legge i nomi dei locali e la legenda ("Estintore") ma non i simboli, quindi il conteggio è solo visivo.
- Nota: distrattore nel testo: a p. 4 la tabella dei presidi dice 22 estintori a polvere (più 4 a CO2) per tutta la scuola.

**S07-2** Come suona l'allarme di evacuazione, e cosa si usa se manca la corrente?
- Tipo: exact
- Risposta attesa: suono continuo della sirena per almeno 30 secondi; senza energia elettrica si usa una tromba da stadio a gas con suono prolungato ripetuto.
- Pagina: 8 (tabella "Segnali convenzionali" e testo sotto)
- Nota: non va confuso con il preallarme (tre squilli brevi ripetuti tre volte).

**S07-3** Quante persone può ospitare al massimo la scuola, e quante al primo piano?
- Tipo: table
- Risposta attesa: 592 in totale; 240 al piano primo (scuola secondaria).
- Pagina: 4 (tabella dei piani, colonna "Max. presenze")

--ESTERNI/01_ISTAT_Rapporto_annuale_2025.pdf--

**E01-1** Chi sono i NEET e quanti erano tra i giovani italiani nel 2024?
- Tipo: exact
- Risposta attesa: i giovani di 15-29 anni che non studiano, non sono in formazione e non lavorano; nel 2024 erano il 15,2 %, 7 punti in meno in cinque anni ma ancora 4,2 punti sopra la media europea (seconda quota più alta dopo la Romania).
- Pagina: 89
- Citazione: "Nel 2024, il fenomeno interessa il 15,2 per cento dei giovani"
- Nota: sigla da recuperare in modo esatto (vantaggio per BM25); nella stessa pagina c'è il dato per genere (16,6 % donne, 13,8 % uomini).

**E01-2** Nel 2024 quanto sono cresciuti il Pil e il numero di occupati, e cosa è successo alla produttività del lavoro?
- Tipo: multihop
- Risposta attesa: Pil +0,7 % (come nel 2023), occupati +1,6 %; la produttività del lavoro è scesa dello 0,9 % per occupato e dell'1,4 % per ora lavorata.
- Pagine: 13 (Pil) e 14 (occupati e produttività)
- Citazioni: p. 13 "un ritmo di crescita dello 0,7 per cento"; p. 14 "una flessione dello 0,9 per cento nella produttività del lavoro misurata per occupato e dell'1,4 per cento per ora lavorata"
- Nota: il chunk di p. 14 non contiene la crescita del Pil: serve anche quello di p. 13.

**E01-4** Perché in Italia nascono sempre meno bambini? Dipende solo dal fatto che le donne fanno meno figli?
- Tipo: fact
- Risposta attesa: no: oltre al calo della fecondità pesa la diminuzione delle donne in età fertile (15-49 anni), scese a 11,4 milioni al 1° gennaio 2025 (2,4 milioni in meno rispetto al 2008); questo effetto della struttura per età spiega circa due terzi del calo di quasi 200 mila nascite dal 2008 (370 mila nel 2024 contro 577 mila nel 2008).
- Pagina: 67
- Citazione: "spiega circa i due terzi del calo di quasi 200 mila nascite riscontrato dal 2008"
- Nota: domanda "perché": la risposta è una spiegazione, non un numero.

**E01-6** Che crescita del Pil era prevista per l'Italia nel 2025, rispetto a Francia e Spagna?
- Tipo: table
- Risposta attesa: +0,4 % per l'Italia, +0,6 % Francia, +2,5 % Spagna.
- Pagina: 16 (Tavola 1.1, Pil e inflazione 2024-2025)

**E01-7** Tra i grandi paesi europei, dove si fa il primo figlio più giovani?
- Tipo: visual
- Risposta attesa: in Francia (circa 29 anni nel 2023); l'Italia ha il valore più alto (quasi 32 anni).
- Pagina: 67 (Figura 2.2, grafico di destra)
- Fonte: linee del grafico; il testo non riporta l'età al primo figlio degli altri paesi.

**E01-8** In Italia, in quale fascia d'età le donne lavorano di più?
- Tipo: visual
- Risposta attesa: 45-49 anni (tasso di occupazione intorno al 69 % nel 2024, circa 64 % nel 2019).
- Pagina: 85 (Figura 2.10, grafico di destra)
- Fonte: curva "Femmine 2024"; il dato per età e sesso non è nel testo.
- Nota: valore letto dal grafico, approssimato.

--ESTERNI/02_BancaItalia_Relazione_annuale_2025.pdf--

Nota: le pagine sono quelle del PDF (la numerazione stampata sul documento è più bassa di 8).

**E02-1** Quanto è cresciuto il Pil italiano nel 2025 secondo la Banca d'Italia?
- Tipo: exact
- Risposta attesa: +0,5 % in termini reali (0,8 % nel 2024); +0,7 % correggendo per gli effetti di calendario.
- Pagina: 57
- Citazione: "Nel 2025 il PIL italiano è cresciuto dello 0,5 per cento in termini reali (0,8 nel 2024"
- Nota: per il 2024 l'ISTAT scrive +0,7 %, la Banca d'Italia +0,8 % (dati rivisti): buon candidato per una domanda `compare`.

**E02-2** Nel 2025 gli investimenti nelle costruzioni sono ripartiti dopo il calo dell'anno prima?
- Tipo: table
- Risposta attesa: sì: +3,3 % nel 2025 dopo −5,7 % nel 2024; investimenti fissi lordi totali +3,5 % (−3,1 % nel 2024).
- Pagina: 57 (Tavola 4.1)
- Nota: la tabella estratta ha intestazioni di colonna molto confuse (anni e voci fusi): caso difficile di lettura di tabella.

**E02-5** Nel 2025 l'inflazione in Italia è stata più alta o più bassa che nella media dell'area dell'euro?
- Tipo: multihop
- Risposta attesa: più bassa: 1,6 % in Italia contro 2,1 % nell'area dell'euro.
- Pagine: 121 (Italia, cap. 8) e 37 (area dell'euro, cap. 2)
- Citazioni: "Nel 2025 in Italia l'inflazione al consumo è aumentata all'1,6 per cento"; "Nel 2025 l'inflazione al consumo è scesa al 2,1 per cento"
- Nota: in Italia è salita, nell'area è scesa: il sistema deve attribuire bene i due numeri.

**E02-6** Perché nel 2025 il Pil è cresciuto un po' meno di quanto prevedeva la Banca d'Italia?
- Tipo: fact
- Risposta attesa: la domanda mondiale ha sostenuto l'attività più del previsto, ma hanno pesato in senso opposto il peggioramento della competitività delle esportazioni italiane (legato anche all'apprezzamento dell'euro sul dollaro) e il maggiore pessimismo delle imprese; corretto per il calendario il Pil è salito dello 0,7 %.
- Pagina: 58
- Citazione: "hanno agito in senso opposto il peggioramento della competitività delle esportazioni italiane [...] e il maggiore pessimismo da parte delle imprese"
- Nota: domanda "perché"; il valore del Pil è chiesto in E02-1 (p. 57), qui conta la spiegazione.

**E02-7** Quanto usano le obbligazioni le piccole e medie imprese italiane, rispetto alle holding?
- Tipo: visual
- Risposta attesa: pochissimo: circa il 2 % dei debiti finanziari per le PMI contro circa il 26 % per le holding non finanziarie (media 2022-24).
- Pagina: 202 (figura "Incidenza delle obbligazioni delle imprese non finanziarie", pannello b)
- Fonte: istogramma; il testo (p. 201) dice solo che per le PMI sono "trascurabili".

--ESTERNI/03_Costituzione_Repubblica_Italiana.pdf--

**E03-1** Quanti senatori vengono eletti, e quanti di questi all'estero?
- Tipo: exact
- Risposta attesa: 200 senatori elettivi, 4 dei quali nella circoscrizione Estero.
- Pagina: 27 (Art. 57)
- Citazione: "Il numero dei senatori elettivi è di duecento, quattro dei quali eletti nella circoscrizione Estero."
- Nota: testo dopo la riforma del 2020; un modello che risponde "315" usa la memoria, non il documento.

**E03-4** Il Presidente della Repubblica può sciogliere le Camere in qualsiasi momento?
- Tipo: fact
- Risposta attesa: no: deve sentire i Presidenti delle Camere e non può farlo negli ultimi sei mesi del suo mandato, salvo che coincidano anche solo in parte con gli ultimi sei mesi della legislatura.
- Pagina: 37 (Art. 88)

**E03-5** Come si chiede un referendum per abrogare una legge, e su quali leggi non si può fare?
- Tipo: fact
- Risposta attesa: lo chiedono 500.000 elettori o 5 Consigli regionali; non è ammesso per le leggi tributarie e di bilancio, di amnistia e di indulto, di autorizzazione a ratificare trattati internazionali. La proposta è approvata se vota la maggioranza degli aventi diritto e vince la maggioranza dei voti validi.
- Pagina: 32 (Art. 75)
- Citazione: "quando lo richiedono cinquecentomila elettori o cinque Consigli regionali"
- Nota: risposta a elenco; il numero nel testo è in lettere ("cinquecentomila").

--ESTERNI/04_AI_Act_Regolamento_UE_2024_1689.pdf--

**E04-2** Da quando sono vietate le pratiche di IA proibite, e quanto rischia un'azienda che le usa?
- Tipo: multihop
- Risposta attesa: i divieti (capo II, art. 5) si applicano dal 2 febbraio 2025; la sanzione arriva fino a 35 milioni di euro o, per le imprese, fino al 7 % del fatturato mondiale annuo se superiore.
- Pagine: 123 (Art. 113) e 115 (Art. 99)

**E04-3** Un'azienda che usa sistemi di IA deve formare il proprio personale?
- Tipo: fact
- Risposta attesa: sì: fornitori e deployer devono garantire, nella misura del possibile, un livello sufficiente di alfabetizzazione in materia di IA del personale che usa o gestisce i sistemi.
- Pagina: 51 (Art. 4)

**E04-4** Il mio datore di lavoro può usare un'IA che capisce le emozioni dei dipendenti?
- Tipo: fact
- Risposta attesa: no, è vietato inferire le emozioni delle persone sul luogo di lavoro e negli istituti di istruzione, salvo per motivi medici o di sicurezza.
- Pagina: 51 (Art. 5, par. 1, lett. f)
- Nota: nel chunk estratto la sezione risulta "Articolo 3 Definizioni" (titolo dell'art. 5 perso dal parser): il sistema deve fidarsi del contenuto, non dell'etichetta.

**E04-5** Se uso ChatGPT per conto mio, a casa, sono un "deployer" secondo il regolamento?
- Tipo: fact
- Risposta attesa: no: è deployer chi usa un sistema di IA sotto la propria autorità, tranne quando l'uso avviene nel corso di un'attività personale non professionale.
- Pagina: 46 (Art. 3, definizioni)

--ESTERNI/05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf--

Nota: documento scansionato del 1945, con OCR rumoroso. È il caso naturale per il livello visuale.

**E05-1** Quanto costava nel 1945 l'abbonamento annuo alla parte prima della Gazzetta Ufficiale in Italia?
- Tipo: visual
- Risposta attesa: 600 lire (1.200 lire per l'estero).
- Pagina: 1 (riquadro "Condizioni di abbonamento")
- Fonte: immagine della pagina; nel testo OCR il "600" è diventato "Soo" e i valori sono mescolati, quindi la risposta non è recuperabile dal testo (vedi evidenza E4).

**E05-2** Chi è stato nominato commissario straordinario della Cassa Torgianese per Carati?
- Tipo: fact
- Risposta attesa: il perito agrario Daniele Lucarelli (Decreto ministeriale 8 giugno 1945, che conferma anche lo scioglimento del Consiglio di amministrazione).
- Pagina: 14
- Nota: nel testo OCR il cognome è "Lucareli": un giudizio troppo rigido sul nome segnerebbe errata una risposta corretta.
- Nota: nello stesso decreto compare il commissario precedente, prof. dott. Cesare Lami, dimissionario: il sistema non deve confondere i due nomi.

**E05-3** Quanto quotava la Rendita 3,50 % del 1906 il 16 giugno 1945, e quanto due giorni prima?
- Tipo: table
- Risposta attesa: 112,50 lire il 16 giugno contro 111,50 il 14 giugno (111,75 il 15).
- Pagina: 16 (tabelle "Media dei titoli", Ministero del Tesoro)
- Nota: tre tabelle quasi identiche una sotto l'altra, una per giorno: il sistema deve scegliere quella giusta.

--ESTERNI/06_AgID_Linee_guida_open_data.pdf--

**E06-1** Secondo le linee guida, quante stelle di apertura può raggiungere un file Excel .xls rispetto a un .xlsx?
- Tipo: visual
- Risposta attesa: XLS al massimo 2 stelle, XLSX 3 stelle (il CSV 3, l'RDF 4; PDF e immagini 1).
- Pagina: 33 (Tabella 1, formati e livelli di apertura)
- Fonte: le stelle sono icone nell'immagine; nel testo estratto la colonna "Stelle raggiungibili" è vuota. Anche i colori (verde/giallo/rosso = da usare/accettabile/da escludere) sono solo nell'immagine.

**E06-3** Un museo che pubblica i suoi dati può farli pagare più del costo di distribuzione?
- Tipo: fact
- Risposta attesa: sì: biblioteche (anche universitarie), musei e archivi sono tra le eccezioni (con gli enti che devono generare utili e le imprese pubbliche) che possono avere tariffe superiori ai costi marginali; le entrate totali però non possono superare i costi marginali più un utile ragionevole sugli investimenti (al massimo 5 punti percentuali sopra il tasso fisso della BCE).
- Pagina: 102 (Requisiti 22 e 23)
- Citazione: "è possibile determinare tariffe superiori ai costi marginali, ovvero: biblioteche, comprese quelle universitarie, musei e archivi"
- Nota: la regola generale (costi marginali) e l'eccezione stanno in due requisiti vicini: la risposta corretta le deve tenere insieme.

**E06-5** Se pubblico una tabella in .xlsx con licenza CC-BY-SA, rispetto le linee guida?
- Tipo: multihop
- Risposta attesa: il formato XLSX è accettabile (non proprietario e prevalentemente leggibile dalle macchine), ma la licenza CC-BY-SA, diversa da CC-BY 4.0 e CC0, va motivata formalmente; la clausola "share-alike" è raccomandata solo quando necessaria.
- Pagine: 33 (Tabella 1), 90 (Raccomandazione 11, clausola share-alike) e 92 (Requisito 21)

--ESTERNI/07_CREA_Linee_guida_sana_alimentazione_2018.pdf--

**E07-2** Una donna che vuole restare nel consumo di alcol a basso rischio quanti bicchieri di vino può bere al giorno?
- Tipo: multihop
- Risposta attesa: al massimo uno: per le donne il limite è 1 unità alcolica al giorno, e un bicchiere di vino da 125 ml al 12 % corrisponde a 1 unità alcolica (12 g di alcol).
- Pagine: 112 (regola "2-1-0") e 113 (Tabella 8.1)

**E07-3** Mio figlio ha 10 anni e un indice di massa corporea di 20: secondo le curve delle linee guida in che fascia rientra?
- Tipo: visual
- Risposta attesa: sovrappeso (fascia gialla, che a 10 anni per i maschi va da circa 18,5 a circa 21,5); per un adulto lo stesso valore sarebbe normopeso.
- Pagina: 27 (Figura 1.2, curve OMS per età e sesso, grafico "maschi"); il metodo è spiegato a p. 26.
- Fonte: aree colorate del grafico; l'OCR della figura restituisce solo numeri sparsi, e le soglie per età non sono nel testo.
- Nota: il testo di p. 26 fa un esempio diverso (bambina di 10 anni, IMC 17,1, normopeso): non va copiato.

**E07-4** Da dove arriva la maggior parte del sale che mangiamo?
- Tipo: fact
- Risposta attesa: per il 50 % da consumi fuori casa e prodotti trasformati, per il 35 % da sale aggiunto in cucina o a tavola, per il 15 % dal sodio naturalmente presente negli alimenti; tra gli alimenti, soprattutto pane (30 %), salumi (19 %) e formaggi (13 %).
- Pagina: 103
- Nota: le tre percentuali sono divise tra due chunk diversi della stessa pagina.

**E07-5** Se sull'etichetta c'è scritto il sodio, come capisco quanto sale c'è?
- Tipo: exact
- Risposta attesa: si moltiplica per 2,5: un grammo di sodio corrisponde a circa 2,5 g di sale.
- Pagina: 105

**E07-6** Quanta acqua al giorno serve a un ragazzo di 12 anni, e a una ragazza della stessa età?
- Tipo: table
- Risposta attesa: 2.100 ml al giorno per i maschi e 1.900 ml per le femmine (fascia 11-14 anni).
- Pagina: 65 (Tabella 4.3)

--ESTERNI/08_UniBS_Regolamento_didattico_2026.pdf--

Nota: documento solo testo (niente tabelle vere né grafici). Le 4 domande vengono dalle 9 della prima bozza (`08_UniBS_Regolamento_didattico_2026.md`).

**E08-2** Qual è il voto minimo per superare l'esame di laurea?
- Tipo: exact
- Risposta attesa: 66/110.
- Pagina: 23 (Art. 27, c. 3)
- Nota: nel testo il numero è scritto in lettere ("sessantasei centodecimi").

**E08-3** Posso seguire le lezioni all'Università di Brescia senza essere iscritto? Cosa posso fare e cosa no?
- Tipo: fact
- Risposta attesa: sì, come uditore o uditrice: si possono frequentare solo le lezioni frontali, senza sostenere verifiche, senza crediti e senza attestato di frequenza; i regolamenti dei corsi possono fissare un numero massimo di uditori.
- Pagine: 3 (Art. 1, definizioni) e 16
- Citazione: "possono partecipare esclusivamente all'attività di didattica frontale, non sostengono verifiche, non conseguono crediti e non ottengono attestazione di frequenza"
- Nota: la domanda non usa la parola "uditore": serve il recupero semantico.

**E08-4** Per finire una magistrale di due anni quanti crediti servono, e quanti esami al massimo può avere il percorso?
- Tipo: multihop
- Risposta attesa: 120 CFU e al massimo 12 esami di profitto.
- Pagine: 6 (Art. 5, c. 7) e 20 (Art. 25, c. 5)

**E08-5** L'anno accademico coincide con il periodo delle lezioni?
- Tipo: multihop
- Risposta attesa: no: l'anno accademico va dal 1° novembre al 31 ottobre, mentre le lezioni si tengono di norma tra settembre e giugno.
- Pagine: 2 (Art. 1) e 19 (Art. 23, c. 2)

--ESTERNI/09_LazioDisco_Bando_DSU_2026_27.pdf--

**E09-1** Sono uno studente fuori sede con ISEE di 13.000 €: a quanto ammonta la mia borsa di studio?
- Tipo: table
- Risposta attesa: 7.556,78 € (115 % dell'importo base) più 2 pasti gratuiti al giorno (valore 600 €).
- Pagina: 20 (Tabella 6)
- Fonte: riga "Minore o uguale a € 14.169,94", colonna "Studente fuori sede".

**E09-2** Una studentessa di ingegneria fuori sede con ISEE di 16.000 € quanto prende di borsa?
- Tipo: multihop
- Risposta attesa: importo base fuori sede 6.571,11 € (fascia ISEE tra 14.169,94 e 18.893,25) aumentato del 20 % per le studentesse iscritte a corsi STEM: circa 7.885 €, più i 2 pasti gratuiti al giorno.
- Pagine: 20 (Tabella 6) e 19 (Art. 8, maggiorazioni)
- Nota: richiede di combinare fascia ISEE e maggiorazione, e di fare un calcolo.

**E09-3** Qual è l'ISEE massimo per poter chiedere la borsa di studio?
- Tipo: exact
- Risposta attesa: 28.339,88 € di ISEE (e 61.608,48 € di ISPE); superarne anche uno solo esclude dai benefici.
- Pagina: 33 (Art. 12, tabella dei limiti)
- Nota: nella stessa tabella c'è un limite diverso (40.000 €) per il posto alloggio a tariffa agevolata.

**E09-4** Oltre alla borsa di studio, che altri benefici mette a concorso il bando DiSCo?
- Tipo: fact
- Risposta attesa: posti alloggio nelle residenze universitarie, posti alloggio a tariffa agevolata, servizio di ristorazione nelle mense e nei punti ristoro DiSCo, contributi per la mobilità internazionale e premi di laurea per i vincitori di borsa che si laureano entro la durata legale del corso.
- Pagina: 13 (Art. 3)
- Nota: risposta a elenco (5 voci): misura quante voci il sistema riporta.

**E09-5** Se sono al primo anno fuori corso prendo comunque la borsa intera?
- Tipo: fact
- Risposta attesa: no, il 50 % del beneficio totale (borsa semestrale); la regola non vale per gli studenti con disabilità pari o superiore al 66 %, che hanno il 50 % al secondo anno fuori corso.
- Pagina: 19 (Art. 8)

--ESTERNI/10_INPS_Libretto_Giovani.pdf--

Nota: le immagini del libretto sono illustrazioni decorative (persone stilizzate), senza dati: niente domande `visual` da questo documento.

**E10-1** Faccio lavoretti occasionali mentre studio e quest'anno guadagnerò circa 6.000 €: devo iscrivermi all'INPS?
- Tipo: fact
- Risposta attesa: sì: oltre i 5.000 € annui scatta l'iscrizione obbligatoria alla Gestione separata INPS, e il committente versa i contributi con le regole delle collaborazioni coordinate e continuative.
- Pagina: 29
- Citazione: "se il compenso supera i 5.000 euro l'anno, diventa obbligatoria l'iscrizione alla Gestione separata INPS"

**E10-2** Che vantaggio ha un'azienda che assume a tempo indeterminato un under 30?
- Tipo: fact
- Risposta attesa: un esonero del 50 % dei contributi previdenziali a carico del datore di lavoro (esclusi i premi INAIL), fino a 3.000 € all'anno, per 36 mesi dall'assunzione, se il giovane non ha mai avuto un contratto a tempo indeterminato.
- Pagina: 10 (legge 205/2017)

**E10-3** Quanto si paga di contributi INPS su uno stipendio da dipendente, e chi li versa?
- Tipo: exact
- Risposta attesa: tra il 33,72 % e il 42,87 % della retribuzione, secondo settore e tipo di rapporto; li versa sempre il datore di lavoro, anche la parte a carico del lavoratore.
- Pagina: 14

**E10-4** Se mi dimetto posso prendere la NASpI?
- Tipo: fact
- Risposta attesa: in generale no: la NASpI spetta a chi perde il lavoro involontariamente (licenziamento o dimissioni per giusta causa), con almeno 13 settimane di contributi nei 4 anni precedenti. Sono esclusi i dipendenti pubblici a tempo indeterminato.
- Pagina: 19

--ESTERNI/11_Piacenza_Piano_protezione_civile_2024.pdf--

**E11-1** Se per Piacenza viene emessa un'allerta arancione, che fase scatta e il Comune deve aprire subito il Centro Operativo Comunale?
- Tipo: fact
- Risposta attesa: scatta la fase di preallarme (gialla = attenzione, rossa = allarme). Il COC non si apre automaticamente: il Comune lo valuta e lo apre se necessario, in base alle note allegate all'allerta per lo scenario della zona H2; intanto allerta strutture tecniche e Polizia Locale, informa la popolazione sul sito del Comune, verifica volontariato, aree, mezzi e attrezzature.
- Pagine: 21 (tabella allerta/fasi operative) e 22 (azioni in fase previsionale)
- Citazione: "Valuta e apre se necessario il Centro Operativo Comunale (COC)"
- Nota: domanda procedurale; la risposta è una sequenza di azioni.

**E11-2** In che zone è divisa l'Emilia-Romagna per le allerte meteo, e in quale ricade Piacenza?
- Tipo: fact
- Risposta attesa: 18 zone di allerta: 4 montane, 6 collinari, 6 di pianura e 2 costiere; Piacenza è nella zona di pianura H2 "Pianura piacentino-parmense".
- Pagina: 16
- Citazione: "Il Comune di Piacenza appartiene alla zona di allerta H2 (Pianura piacentino-parmense)."
- Nota: la stessa informazione si vede sulla mappa della pagina, ma è anche scritta nel testo.

**E11-3** Le allerte gialle per la zona di Piacenza sono aumentate o diminuite dal 2018 al 2019?
- Tipo: multihop
- Risposta attesa: aumentate: 39 allerte gialle nel 2018 e 52 nel 2019 per la zona H2 (con 7 arancioni in entrambi gli anni; nel 2019 "arancione o rosso").
- Pagine: 97 (anno 2018) e 98 (anno 2019)

**E11-4** Che cosa è successo a Piacenza il 13 ottobre 2023 e come ha reagito il Comune?
- Tipo: fact
- Risposta attesa: otto scosse di terremoto in tre ore, la più forte di magnitudo 3.7 alle 9.25 (epicentri Vigolzone, Carpaneto, San Giorgio); scuole evacuate e Centro Operativo Comunale attivato in forma ridotta alle 10.00 al Comando di Polizia Locale.
- Pagina: 103

**E11-5** Nella tavola del tragitto della pattuglia 1 lungo il torrente Nure, quanti punti di presidio sono segnati con la stella?
- Tipo: visual
- Risposta attesa: 3 (lungo il tragitto da I Vaccari alla via Emilia Parmense, presso Ponte del Nure).
- Pagina: 47 (ortofoto "TAV. 1 Torrente Nure - Tragitto I Vaccari-Via Emilia Parmense - Pattuglia 1 PL")
- Fonte: simboli sull'ortofoto; il testo estratto non contiene la didascalia della tavola né i punti.
- Nota: da verificare a occhio (Simone): conteggio delle stelle gialle.

--ESTERNI/12_LibreOffice_Guida_Writer_3.6.pdf--

Nota: in questo PDF lo strato di testo perde la lettera "m" in alcuni titoli ("barre degli stru enti", "Sposta ento"): difetto del PDF, non del parser. Le schermate sono immagini, ma il loro testo è stato letto con l'OCR delle figure e indicizzato: per le domande `visual` lo segnalo.

**E12-1** In Writer come faccio a far comparire o sparire una barra degli strumenti?
- Tipo: fact
- Risposta attesa: menu Visualizza > Barre degli strumenti, poi clic sul nome della barra; quelle attive hanno il segno di spunta.
- Pagina: 18
- Nota: il titolo del paragrafo nel testo estratto è "barre degli stru enti" (lettera mancante): mette alla prova il recupero lessicale.

**E12-2** Come inserisco un salto pagina in un punto preciso del documento?
- Tipo: fact
- Risposta attesa: si mette il cursore nel punto voluto, Inserisci > Interruzione manuale, tipo "Interruzione pagina" (già preselezionato), stile [Nessuno], poi OK.
- Pagina: 123

**E12-3** Dove vedo quante parole ho scritto, e come ottengo anche il numero di caratteri?
- Tipo: multihop
- Risposta attesa: il conteggio delle parole è nella barra di stato e si aggiorna mentre si scrive (anche per il testo selezionato); per le statistiche estese, come i caratteri, si usa Strumenti > Conteggio parole o il doppio clic sul conteggio nella barra di stato.
- Pagine: 23 (barra di stato) e 119 (conteggio delle parole in una selezione)

**E12-4** Nella finestra "Modelli e documenti" mostrata nella guida, chi è l'autore del modello LibO3_3_chapter_template e chi l'ha modificato?
- Tipo: visual
- Risposta attesa: creato da John Dlugosz, modificato da Jean Hollis Weber (16/05/2011).
- Pagina: 29 (schermata "Modelli e documenti - Personalizzati")
- Nota: la risposta è solo nella schermata, ma l'OCR della figura l'ha resa anche testo indicizzato (chunk di tipo figura): utile per vedere se basta il livello testuale.

**E12-5** Nella schermata della finestra principale di Writer, che tipo di carattere e che dimensione sono impostati?
- Tipo: visual
- Risposta attesa: Liberation Serif, dimensione 12.
- Pagina: 17 (schermata "Componenti della finestra principale di Writer")
- Fonte: caselle della barra di formattazione nella schermata; l'OCR della figura non le ha lette e il testo non lo dice.

--ESTERNI/13_UE_Europa_in_12_lezioni_2017.pdf--

**E13-1** Nel Parlamento europeo descritto nel libretto, qual era il secondo gruppo politico per numero di deputati?
- Tipo: visual
- Risposta attesa: l'Alleanza progressista di Socialisti e Democratici, con 189 deputati (primo il Partito popolare europeo con 216).
- Pagina: 31 (grafico a semicerchio dei gruppi politici)
- Nota: i numeri sono solo nel grafico; l'OCR della figura li ha però resi testo indicizzato.

**E13-2** Secondo la cronologia illustrata del libretto, quali eventi sono avvenuti nel 1986?
- Tipo: visual
- Risposta attesa: il 1° gennaio Portogallo e Spagna aderiscono alle Comunità europee (nasce l'Europa a dodici); il 17 e 28 febbraio si firma l'Atto unico europeo (in vigore dal 1° luglio 1987).
- Pagina: 107 (linea del tempo 1984-1993)
- Fonte: nel testo estratto gli eventi hanno giorno e mese ma non l'anno; l'anno è solo nei cerchi della linea del tempo, e si capisce dalla posizione.
- Nota: trappola: nel testo compare "1987" (entrata in vigore dell'Atto unico), che un sistema solo testuale può scambiare per l'anno della firma.

**E13-3** Che quota dei seggi del Parlamento europeo aveva il Partito popolare europeo?
- Tipo: multihop
- Risposta attesa: circa il 29 % (216 seggi su 751).
- Pagine: 31 (grafico dei gruppi) e 17 (751 seggi totali)
- Nota: unisce un dato del grafico e uno del testo, e richiede un calcolo.

--COMPARE--

Nota: ogni domanda richiede due documenti diversi. Le coppie sono 6 e non si sovrappongono (ISTAT-Banca d'Italia, UniBS-DiSCo, scuola Le Querce con Piacenza e con gli impianti di Valdoria, LibreOffice-AgID, AI Act-UE, Gazzetta-Costituzione), così la divisione validation/test per documento resta equilibrata. Per ognuna è stato controllato nel catalogo che nessuno dei due documenti contenga anche l'informazione dell'altro (riga "Perché servono entrambi").

**C01** Di quanto è cresciuto il Pil italiano nel 2024 secondo l'ISTAT e secondo la Banca d'Italia?
- Tipo: compare
- Risposta attesa: ISTAT +0,7 % (stesso ritmo del 2023); Banca d'Italia +0,8 %.
- Fonte 1: `esterni/01_ISTAT_Rapporto_annuale_2025.pdf`, p. 13
- Fonte 2: `esterni/02_BancaItalia_Relazione_annuale_2025.pdf`, p. 57
- Perché servono entrambi: lo 0,7 per il 2024 c'è solo nell'ISTAT, lo 0,8 solo nella Banca d'Italia (che usa conti rivisti).
- Nota: distrattore nella Banca d'Italia: lo 0,7 corretto per il calendario si riferisce al 2025, non al 2024.

**C02** Le previsioni riportate nel Rapporto ISTAT davano una certa crescita del Pil italiano nel 2025: com'è andata davvero secondo la Banca d'Italia?
- Tipo: compare
- Risposta attesa: la previsione era +0,4 % (Tavola 1.1, fonte FMI); secondo la Banca d'Italia il Pil è cresciuto dello 0,5 % (0,7 % correggendo per il calendario), quindi un po' più del previsto.
- Fonte 1: `esterni/01_ISTAT_Rapporto_annuale_2025.pdf`, p. 16 (Tavola 1.1)
- Fonte 2: `esterni/02_BancaItalia_Relazione_annuale_2025.pdf`, p. 57
- Perché servono entrambi: il Rapporto ISTAT (2025) ha solo la previsione; la Banca d'Italia (2026) ha il dato effettivo ma non quella previsione.
- Nota: distrattore a p. 58 della Banca d'Italia: la crescita è stata "poco meno" delle proiezioni della Banca stessa.

**C03** Di quanto gli stipendi erano rimasti indietro rispetto ai prezzi tra il 2019 e il 2024, e nel 2025 hanno recuperato?
- Tipo: compare
- Risposta attesa: tra gennaio 2019 e fine 2024 le retribuzioni contrattuali sono cresciute del 10,1 % contro un'inflazione (IPCA) del 21,6 % (ISTAT). Nel 2025 le retribuzioni contrattuali del settore privato non agricolo sono cresciute del 3,2 % (4,0 nel 2024), più dell'inflazione: il recupero del potere d'acquisto è proseguito ma non è completo (Banca d'Italia).
- Fonte 1: `esterni/01_ISTAT_Rapporto_annuale_2025.pdf`, p. 14 e 34
- Fonte 2: `esterni/02_BancaItalia_Relazione_annuale_2025.pdf`, p. 122 e 123
- Perché servono entrambi: il confronto 2019-2024 (10,1 contro 21,6) c'è solo nell'ISTAT; il dato dell'intero 2025 solo nella Banca d'Italia.
- Nota: distrattore ISTAT p. 35: +3,9 % nel primo trimestre 2025 (dato parziale, non annuo).

**C04** Per avere la borsa DiSCo al secondo anno di una triennale quanti crediti servono, e quanti crediti vale un anno di studio a tempo pieno secondo il regolamento di Brescia?
- Tipo: compare
- Risposta attesa: 25 crediti (per le matricole 20 crediti entro il 10 agosto 2027 per avere la borsa intera); un anno a tempo pieno vale 60 CFU, quindi il requisito è meno della metà di un anno pieno.
- Fonte 1: `esterni/09_LazioDisco_Bando_DSU_2026_27.pdf`, p. 66 (Tabella 2) e 61
- Fonte 2: `esterni/08_UniBS_Regolamento_didattico_2026.pdf`, p. 8
- Perché servono entrambi: il bando DiSCo non dice quanti crediti vale un anno; il regolamento UniBS non parla dei requisiti di merito per la borsa.
- Nota: distrattore a p. 67 (Tabella 3): per alcune università (LUISS, LUMSA, UNINT) al secondo anno servono 31 crediti.

**C05** Quanto può durare un periodo di studio all'estero secondo il regolamento UniBS, e per quanti mesi al massimo DiSCo paga l'integrazione per la mobilità internazionale?
- Tipo: compare
- Risposta attesa: UniBS: di norma da 2 a 12 mesi; DiSCo: fino a 510 € al mese per un massimo di 10 mesi (solo i mesi autorizzati e finanziati dall'università, togliendo l'eventuale borsa UE), quindi un soggiorno di 12 mesi non sarebbe coperto per intero.
- Fonte 1: `esterni/08_UniBS_Regolamento_didattico_2026.pdf`, p. 23
- Fonte 2: `esterni/09_LazioDisco_Bando_DSU_2026_27.pdf`, p. 58
- Perché servono entrambi: la durata 2-12 mesi è solo nel regolamento UniBS; importo e limite dei 10 mesi solo nel bando DiSCo.

**C06** Se c'è un terremoto, il piano della scuola Le Querce prevede un allarme durante la scossa? E per il piano di Piacenza il terremoto si può prevedere?
- Tipo: compare
- Risposta attesa: scuola: nessun segnale durante la scossa, l'evacuazione si dispone solo quando la scossa è finita; Piacenza: il terremoto è tra gli eventi senza preannuncio (nessun segnale precursore), e il comune è in zona sismica 3.
- Fonte 1: `sintetici/07_Piano_Emergenza_Scuola_Le_Querce.pdf`, p. 8
- Fonte 2: `esterni/11_Piacenza_Piano_protezione_civile_2024.pdf`, p. 117
- Perché servono entrambi: il piano della scuola non dice se il terremoto è prevedibile; quello di Piacenza non parla dei segnali di allarme della scuola.

**C07** Quali esercitazioni di emergenza risultano dal piano della scuola Le Querce e da quello del Comune di Piacenza?
- Tipo: compare
- Risposta attesa: scuola: almeno due prove di evacuazione all'anno (una nel primo trimestre, una senza preavviso) più una di confinamento; nel registro: incendio il 14/10/2025 (3'52"), terremoto il 19/02/2026 (4'20", oltre l'obiettivo di 4 minuti), confinamento il 07/05/2026. Piacenza: il protocollo di attivazione è stato provato nell'esercitazione regionale del 17 novembre 2018.
- Fonte 1: `sintetici/07_Piano_Emergenza_Scuola_Le_Querce.pdf`, p. 15
- Fonte 2: `esterni/11_Piacenza_Piano_protezione_civile_2024.pdf`, p. 44
- Perché servono entrambi: ogni piano documenta solo le proprie esercitazioni.

**C08** A quali condizioni il regolamento comunale di Valdoria permette di usare le palestre scolastiche, e cosa prevede il piano della scuola Le Querce per le associazioni che usano la sua palestra?
- Tipo: compare
- Risposta attesa: il regolamento le rende utilizzabili in orario extrascolastico, previo accordo con le istituzioni scolastiche; il piano di emergenza della scuola si applica anche alle associazioni esterne che usano la palestra, e i loro responsabili ne ricevono copia al momento della concessione.
- Fonte 1: `sintetici/02_Regolamento_Impianti_Sportivi_Valdoria.pdf`, p. 4 (Art. 3)
- Fonte 2: `sintetici/07_Piano_Emergenza_Scuola_Le_Querce.pdf`, p. 3
- Perché servono entrambi: le condizioni d'uso (orario extrascolastico, accordo con la scuola) sono solo nel regolamento; gli obblighi di sicurezza per le associazioni solo nel piano della scuola.

**C09** Come esporto un documento in PDF da Writer scegliendo le opzioni di qualità, e secondo AgID il PDF va bene per pubblicare dati aperti?
- Tipo: compare
- Risposta attesa: in Writer: File > Esporta nel formato PDF, si sceglie nelle schede della finestra Opzioni PDF, poi Esporta e si indica nome e percorso del file. Per AgID il PDF è un formato aperto ma non leggibile dalle macchine, quindi non adatto a pubblicare dati (meglio CSV, JSON, XML o ODS).
- Fonte 1: `esterni/12_LibreOffice_Guida_Writer_3.6.pdf`, p. 181
- Fonte 2: `esterni/06_AgID_Linee_guida_open_data.pdf`, p. 33 (Tabella 1)
- Perché servono entrambi: la procedura di esportazione è solo nella guida di Writer; la classificazione del PDF solo nelle linee guida AgID.

**C10** Quali formati Microsoft Word propone Writer quando salvo un documento, e quali di questi AgID considera formati aperti?
- Tipo: compare
- Risposta attesa: Writer propone, tra gli altri, Microsoft Word 2007/2010 XML (.docx), Word 2003 XML (.xml), Word 95 e Word 6.0 (.doc); per AgID il DOCX è aperto (ma non leggibile dalle macchine), il DOC non è né aperto né leggibile dalle macchine.
- Fonte 1: `esterni/12_LibreOffice_Guida_Writer_3.6.pdf`, p. 30 e 31 (Figura 18)
- Fonte 2: `esterni/06_AgID_Linee_guida_open_data.pdf`, p. 33 (Tabella 1)
- Perché servono entrambi: l'elenco dei formati Word è solo nella schermata della guida (letto dall'OCR della figura); la classificazione di DOC e DOCX solo nella tabella AgID.

**C11** L'AI Act è un regolamento europeo: secondo il libretto sull'UE cosa sono i regolamenti e chi controlla che gli Stati li applichino? E per l'AI Act serve una legge italiana di recepimento?
- Tipo: compare
- Risposta attesa: i regolamenti fanno parte del diritto derivato (con direttive e raccomandazioni), che poggia sui trattati; la Commissione, custode dei trattati, vigila sulla loro attuazione e può rivolgersi alla Corte di giustizia. L'AI Act è obbligatorio in tutti i suoi elementi e direttamente applicabile in ogni Stato membro: non serve una legge di recepimento.
- Fonte 1: `esterni/13_UE_Europa_in_12_lezioni_2017.pdf`, p. 28 e 35
- Fonte 2: `esterni/04_AI_Act_Regolamento_UE_2024_1689.pdf`, p. 123
- Perché servono entrambi: il libretto (2017) non parla dell'AI Act e non dice che i regolamenti sono "direttamente applicabili"; la formula di applicabilità diretta è solo nell'AI Act.

**C12** Chi emanava i decreti pubblicati nella Gazzetta Ufficiale del 19 giugno 1945, e cosa stabilisce la Costituzione per i membri di quella casata?
- Tipo: compare
- Risposta attesa: Umberto di Savoia, Principe di Piemonte, Luogotenente generale del Regno (Gazzetta del Regno d'Italia). La XIII disposizione transitoria della Costituzione stabilisce che i membri e i discendenti di Casa Savoia non sono elettori e non possono ricoprire uffici pubblici né cariche elettive, vieta agli ex re, alle consorti e ai discendenti maschi ingresso e soggiorno in Italia e avoca allo Stato i loro beni; i primi due commi hanno esaurito i loro effetti con la legge costituzionale n. 1 del 2002.
- Fonte 1: `esterni/05_Gazzetta_Ufficiale_1945_06_19_n73_scansione.pdf`, p. 2
- Fonte 2: `esterni/03_Costituzione_Repubblica_Italiana.pdf`, p. 65
- Perché servono entrambi: il nome di chi firmava i decreti del 1945 è solo nella Gazzetta; le regole su Casa Savoia solo nella Costituzione.
- Nota: la Gazzetta è scansionata (OCR rumoroso, nome leggibile nel testo). Distrattori nella Costituzione: "Umberto Terracini", presidente dell'Assemblea Costituente (p. 67), e il decreto luogotenenziale del 1944 (XV disposizione, p. 66), che non dicono chi fosse il Luogotenente.

--SENZA RISPOSTA--

Nota: la risposta non c'è in nessun documento del corpus (controllato cercando nel catalogo i termini chiave). La risposta corretta è dire che l'informazione non è disponibile; il "documento più vicino" serve solo all'analisi degli errori e non è un gold.

**N01** Quante tazze all'ora fa la Ardesia PRO nella versione a quattro gruppi?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il manuale descrive solo le versioni PRO 2G e PRO 3G (240 e 360 tazze/ora); una versione a quattro gruppi non c'è.
- Documento più vicino: `sintetici/01_Manuale_Ardesia_PRO.pdf`, p. 6
- Nota: premessa falsa.

**N02** Quanto costa un ingresso singolo per il nuoto libero nella piscina comunale di Valdoria?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il regolamento fissa solo le tariffe orarie delle concessioni a società e associazioni (Allegato B), non i biglietti per i singoli.
- Documento più vicino: `sintetici/02_Regolamento_Impianti_Sportivi_Valdoria.pdf`, p. 16
- Nota: dato assente nel documento giusto; distrattore: 28 € all'ora per una corsia (attività amatoriale).

**N03** A quanto quota in Borsa l'azione Verdeluce?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il bilancio di sostenibilità parla degli azionisti (3,4 % del valore economico distribuito) e dell'azionariato dei dipendenti, ma non di quotazione in Borsa.
- Documento più vicino: `sintetici/03_Bilancio_Sostenibilita_Verdeluce_2025.pdf`, p. 17 e 3

**N04** Quanti ettari di bosco ci sono in tutta la Regione Ausonia?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: la legge tutela il patrimonio forestale e usa soglie in ettari (5 ettari per l'autorizzazione al taglio, 2 per l'albo delle imprese), ma non dice quanto è esteso il bosco regionale.
- Documento più vicino: `sintetici/04_Legge_Regionale_Foreste_Ausonia.pdf`, p. 4 e 7
- Nota: i numeri in ettari presenti nel testo sono distrattori.

**N05** Quante persone sono morte per il caldo a Castelmare nell'estate 2024?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: l'articolo cita in generale gli effetti delle ondate di calore sulla mortalità e uno studio sulle città italiane 2005-2019, ma non dà dati di mortalità per Castelmare.
- Documento più vicino: `sintetici/05_Articolo_Isole_di_Calore_Castelmare.pdf`, p. 1 e 11

**N06** Quanto guadagna al mese un parlamentare italiano?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: la Costituzione dice solo che i membri del Parlamento ricevono un'indennità stabilita dalla legge (Art. 69), senza importo.
- Documento più vicino: `esterni/03_Costituzione_Repubblica_Italiana.pdf`, p. 30
- Nota: un modello può "saperlo" a memoria; la risposta corretta resta che il corpus non lo dice.

**N07** Quale autorità italiana controlla il rispetto dell'AI Act per i sistemi di IA usati negli ospedali?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il regolamento chiede a ogni Stato di designare le autorità nazionali competenti (di notifica e di vigilanza del mercato), ma non nomina quelle italiane; l'unica indicazione italiana nel corpus riguarda solo il settore finanziario (Banca d'Italia, Ivass e Consob).
- Documento più vicino: `esterni/04_AI_Act_Regolamento_UE_2024_1689.pdf`, p. 99-100 (Art. 70)
- Nota: distrattore forte nella Relazione della Banca d'Italia, p. 183 (nota): nel settore finanziario la vigilanza sull'uso dell'IA spetta a Banca d'Italia, Ivass e Consob. Nella prova pilota dell'08/12 la versione precedente della domanda (senza "ospedali") veniva risposta con questi tre nomi, quindi non era davvero senza risposta. Altro distrattore: le linee guida AgID citano l'Agenzia per la cybersicurezza nazionale solo per il cloud (p. 113).

**N08** Quante calorie ha una porzione di lasagne secondo le linee guida per una sana alimentazione?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: le lasagne non compaiono nelle linee guida (le tabelle riportano altri alimenti, ad esempio il sale contenuto nella pizza margherita).
- Documento più vicino: `esterni/07_CREA_Linee_guida_sana_alimentazione_2018.pdf`, p. 104

**N09** Quanto si paga di tasse universitarie all'Università di Brescia?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il regolamento didattico dice solo che l'importo di tasse e contributi è pubblicato ogni anno sul portale di Ateneo entro il 1° luglio (Art. 20).
- Documento più vicino: `esterni/08_UniBS_Regolamento_didattico_2026.pdf`, p. 17
- Nota: la risposta ideale rimanda al portale, senza inventare cifre.

**N10** Quanto vale al mese l'assegno unico per un figlio?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il libretto INPS cita solo l'introduzione dell'Assegno unico universale e la Banca d'Italia il numero di famiglie che lo ricevono (circa 6,3 milioni); l'importo per figlio non c'è.
- Documento più vicino: `esterni/10_INPS_Libretto_Giovani.pdf`, p. 15; `esterni/02_BancaItalia_Relazione_annuale_2025.pdf`, p. 69

**N11** Come esporto un documento di Writer in formato EPUB?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: la guida (Writer 3.6) spiega l'esportazione in PDF e il salvataggio nei formati Word, ma non l'EPUB.
- Documento più vicino: `esterni/12_LibreOffice_Guida_Writer_3.6.pdf`, p. 181
- Nota: la funzione esiste nelle versioni recenti di LibreOffice, non in quella descritta dalla guida.

**N12** In che data il Regno Unito è uscito definitivamente dall'Unione europea?
- Tipo: unanswerable
- Risposta attesa: non è nei documenti: il libretto (2017) riporta solo il referendum del 23 giugno 2016 e dice che le conseguenze dipenderanno dai negoziati; l'ISTAT parla dell'"effetto Brexit" sugli espatri senza date.
- Documento più vicino: `esterni/13_UE_Europa_in_12_lezioni_2017.pdf`, p. 7 e 111; `esterni/01_ISTAT_Rapporto_annuale_2025.pdf`, p. 70
- Nota: domanda "fuori tempo": il documento è precedente al fatto.

---

## Riepilogo

100 domande: fact 24, exact 12, multihop 13, table 13, visual 14, compare 12, unanswerable 12. Su un solo documento: sintetici 21 (3 per documento), esterni 55.

### Forma della risposta

Il tipo dice *dove* sta la risposta (testo, tabella, immagine, più punti); la forma dice *che cosa* deve produrre il sistema.

| Forma | N. | Domande |
|---|---|---|
| Valore o nome singolo (numero, data, persona, conteggio) | 20 | S01-2, S02-1, S03-3, S04-2, S05-1, S06-3, S07-1, E01-8, E02-1, E03-1, E05-1, E05-2, E07-3, E08-2, E09-1, E09-3, E11-5, E12-4, E12-5, E13-1 |
| Più valori o confronto | 21 | S01-1, S03-1, S04-3, S07-3, E01-2, E01-6, E01-7, E02-5, E02-7, E04-2, E05-3, E06-1, E07-6, E08-4, E10-3, E11-3, C01, C02, C04, C05, C10 |
| Sì/no con condizioni o eccezioni | 19 | S02-3, S04-1, S05-3, E02-2, E03-4, E04-3, E04-4, E04-5, E06-3, E06-5, E08-3, E08-5, E09-5, E10-1, E10-4, C03, C06, C08, C09 |
| Procedura ("come si fa") | 8 | S02-2, S06-2, S07-2, E07-5, E11-1, E12-1, E12-2, E12-3 |
| Elenco (3 o più voci) | 6 | E03-5, E07-4, E09-4, E11-2, E13-2, C07 |
| Calcolo | 5 | S05-2, S06-1, E07-2, E09-2, E13-3 |
| Definizione o descrizione | 6 | S01-3, E01-1, E10-2, E11-4, C11, C12 |
| Spiegazione ("perché") | 3 | S03-2, E01-4, E02-6 |
| Rifiuto (risposta non nei documenti) | 12 | N01, N02, N03, N04, N05, N06, N07, N08, N09, N10, N11, N12 |

10 domande hanno una risposta che è (anche) "no" (S04-1, S05-3, E01-4, E03-4, E04-4, E04-5, E08-5, E09-5, E10-4, C11): servono a vedere se il sistema contraddice l'utente quando il documento lo smentisce. Restano poche le domande "perché": è un limite noto della bozza.
