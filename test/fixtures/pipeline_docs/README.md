# Synthetic RAG fixture

Questi documenti sintetici sono usati esclusivamente per i test locali del motore multi-pipeline.

## Sistema Aurora

Aurora utilizza un indice denso E5 e un indice lessicale FTS5. La fusione dei ranking usa Reciprocal Rank Fusion con parametro 60.

## Router

Il router selettivo sceglie la pipeline meno costosa compatibile con l'evidenza disponibile. Le domande comparative possono essere inoltrate al percorso iterativo.
