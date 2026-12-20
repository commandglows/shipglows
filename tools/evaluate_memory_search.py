"""Reproducible, offline top-one comparison on synthetic French project queries."""
from tools.semantic_rank import rank_texts, _model

CASES = (
    ("Améliore les mouvements de cette illustration", "Les animations trop rapides me donnent le mal de mer"),
    ("faire pousser des légumes sur une terrasse", "Cultiver tomates balcon"),
    ("réduire le poids des photos", "Compression des images"),
    ("sauvegarde quotidienne", "Daily database backup"),
    ("rester concentré en travaillant chez soi", "Limiter les distractions en télétravail"),
    ("modifier les sous-titres", "Edit video captions"),
    ("mieux protéger la connexion", "Renforcer l’authentification"),
    ("nettoyer le cache", "Nettoyer le cache du moteur"),
    ("préparer le paiement", "Préparer le paiement par carte"),
    ("déplacer la timeline", "Déplacer la timeline du montage"),
)


def evaluate(lexical_only=False):
    documents = [doc for _, doc in CASES]
    hits = false_hits = 0
    for i, (query, _) in enumerate(CASES):
        scores = rank_texts(query, documents, lexical_only=lexical_only)
        if max(scores) >= 0.35:
            if scores.index(max(scores)) == i:
                hits += 1
            else:
                false_hits += 1
    return {"correct": hits, "wrong": false_hits, "abstained": len(CASES) - hits - false_hits}


if __name__ == "__main__":
    print({"model": _model() is not None, "lexical": evaluate(True), "combined": evaluate()})
