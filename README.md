# MeeOpportunity Core

MeeOpportunity Core est un moteur Python de collecte et de traitement d’annonces d’opportunités à l’international. Le périmètre initial couvre les doctorats et les bourses doctorales.

**État du projet** — Le Core peut collecter, normaliser et dédupliquer les annonces candidates de plusieurs requêtes SerpApi. La collecte se lance depuis la ligne de commande ou depuis Python.

## Fonctionnement du Core

### De la recherche au catalogue

```mermaid
flowchart TD
    A["Requêtes CLI ou fichier UTF-8"] --> B["CLI<br/>Vérifie le plafond de requêtes"]
    B --> C["SerpApi<br/>Une page par requête distincte"]
    C --> D["Normalisation<br/>Titre, URL d’origine, fournisseur et horodatage UTC"]
    D --> E["Déduplication par URL canonique"]
    E --> F["Classification des liens EURAXESS"]
    F --> G["Annonces candidates"]
    G -->|"Sans stockage"| H["Sortie JSON<br/>Filtre d’échéance facultatif"]
    G -->|"--database"| I["Catalogue SQLite<br/>Une annonce par URL canonique"]
    I -->|"L’écriture précède le filtrage"| H
    G -.->|"--run-log sans stockage"| J["Journal JSONL<br/>Statut et compteurs de la collecte"]
    I -.->|"--run-log après tentative d’écriture"| J
    C -.->|"Échec SerpApi avec --run-log"| J
```

Le Core conserve l’URL d’origine. Il utilise une clé canonique pour comparer les liens dans un même lot et entre les collectes enregistrées. La classification EURAXESS distingue les fiches d’offres, les pages de financement et les articles. Un format inconnu reste dans les résultats.

### Consultation et revue hors ligne

```mermaid
flowchart LR
    A["Fiche EURAXESS consultée"] --> B["Échéance relevée sur la fiche"]
    B -->|"--record-deadline avec l’URL exacte"| C["Catalogue SQLite"]
    C -->|"--list-stored"| D["Lecture seule et filtres<br/>Titre, type de page et échéance"]
    D --> E["Résultats JSON"]
```

La consultation locale et la saisie d’une échéance ne déclenchent aucun appel à SerpApi. Une date absente reste inconnue. Une date future indique que l’échéance n’est pas dépassée. La disponibilité de l’offre reste à confirmer sur la fiche source.

## Collecter une page de résultats

Avec Python 3.12 ou supérieur et `uv`, exécuter depuis la racine de ce dépôt. L’option `--python 3.12` sélectionne la version minimale déclarée dans `pyproject.toml`.

```sh
uv run --python 3.12 meeopportunity-core
```

La commande affiche `Hello from meeopportunity-core!`.

Pour lancer une collecte, définis `SERPAPI_API_KEY` dans ton environnement, puis passe une requête.

```sh
uv run --locked meeopportunity-core "funded PhD in environmental science"
```

La commande écrit les annonces candidates sur la sortie standard sous forme de tableau JSON. Une échéance inconnue apparaît comme `null`.

Pour regrouper plusieurs recherches, passe chaque requête entre guillemets.

```powershell
uv run --locked meeopportunity-core "funded PhD in ecology" "doctoral scholarships in chemistry"
```

Le Core demande une page à SerpApi par requête distincte et déduplique les résultats sur l’ensemble du lot. La CLI fixe le délai de lecture HTTP à 45 secondes. Une erreur SerpApi interrompt le lot avant l’écriture du JSON.

Pour rejouer le même lot, enregistre les requêtes dans un fichier UTF-8, une par ligne. Les lignes vides et celles qui commencent par `#` sont ignorées. Tu peux combiner le fichier avec des requêtes passées dans la commande. Le Core traite d’abord les requêtes de la commande, puis celles du fichier.

```powershell
uv run --locked meeopportunity-core --query-file requetes.txt --max-queries 10 --run-log collectes.jsonl
```

Ajoute `--max-queries N` pour limiter le nombre de requêtes distinctes d’une collecte. Si le lot dépasse ce plafond, la CLI le refuse avant tout appel à SerpApi. Le plafond s’applique à cette exécution.

Ajoute `--run-log collectes.jsonl` pour enregistrer un résumé de chaque collecte. Le journal local ajoute une ligne JSON par exécution avec les horodatages UTC, le statut, le nombre de requêtes distinctes demandées et le nombre d’annonces dédupliquées avant filtrage. Un échec SerpApi ou SQLite produit le statut `failed` et un nombre d’annonces à `null`. Le journal ne contient ni la clé API ni le texte des requêtes.

Ajoute `--database opportunites.sqlite3` pour enregistrer le lot dans une base SQLite locale avant le filtrage de la sortie JSON. Le Core utilise la même clé d’URL canonique entre les collectes, conserve la première URL d’origine et préserve une échéance connue lorsqu’une nouvelle collecte ne la renseigne pas.

Pour relire la base locale sans clé SerpApi ni accès réseau, utilise `--list-stored`. La commande renvoie le même format JSON, avec les collectes les plus récentes en premier. L’option `--exclude-expired` s’applique aussi à cette lecture.

```powershell
uv run --locked meeopportunity-core --list-stored opportunites.sqlite3 --exclude-expired
```

Tu peux combiner `--search` pour rechercher du texte dans les titres sans tenir compte des majuscules, `--page-type` pour garder un type précis et `--exclude-expired` pour retirer les échéances dépassées. Si aucun résultat ne correspond, la commande renvoie `[]`.

```powershell
uv run --locked meeopportunity-core --list-stored opportunites.sqlite3 --search "écologie" --page-type job_offer --exclude-expired
```

Le champ `deadline_status` vaut `expired` si la date précède celle du jour, `not_passed` si elle tombe aujourd’hui ou plus tard, et `unknown` si elle est absente. La CLI compare les dates à la date locale de la machine avec une précision au jour. Ajoute `--exclude-expired` pour écarter uniquement les échéances dépassées. La disponibilité de l’offre reste à vérifier sur la fiche source.

Chaque résultat SerpApi inclut `source_provider` (`serpapi`) et `collected_at` (horodatage UTC au format ISO 8601). Les résultats d’une même réponse partagent cet horodatage.

Le champ `source_page_type` est déduit de l’URL pour les formats EURAXESS reconnus. Il vaut `job_offer` pour une fiche d’offre, `funding` pour une fiche de financement, `news` pour un article et `null` quand le format est inconnu. La classification conserve aussi les résultats de type inconnu et préserve les URL d’origine.

Pour renseigner l’échéance d’une fiche EURAXESS à partir de son texte, enregistre ce texte dans un fichier UTF-8 contenant le champ `Application Deadline`. Relance la requête avec l’URL exacte du résultat et le chemin du fichier.

```powershell
uv run --locked meeopportunity-core "<requête>" --euraxess-text "<URL exacte de la fiche>" "offre.txt"
```

La CLI utilise le fichier local pour la fiche correspondante et conserve les autres résultats. Si l’URL ne figure pas dans la réponse SerpApi, un message s’affiche sur la sortie d’erreur.

### Depuis Python

```python
import os

import httpx

from meeopportunity_core.ingestion import collect_opportunities

with httpx.Client(timeout=15.0) as client:
    opportunities = collect_opportunities(
        "funded PhD in environmental science",
        api_key=os.environ["SERPAPI_API_KEY"],
        client=client,
    )
```

Le résultat contient des annonces candidates dédupliquées dans l’ordre de découverte. Pour chaque doublon, le Core conserve la première annonce et son URL source d’origine.

Pour enrichir une fiche EURAXESS dont tu disposes déjà du texte, utilise `enrich_job_offer_deadline(opportunity, page_text)` depuis `meeopportunity_core.sources.euraxess`. La fonction lit la date locale dans le champ `Application Deadline`. Les échéances absentes ou ambiguës restent inconnues.

## Revoir le catalogue pilote

Ouvre la fiche EURAXESS et relève sa date limite de candidature. Enregistre la date au format `YYYY-MM-DD` avec l’URL exacte qui figure dans le catalogue.

```powershell
uv run --locked meeopportunity-core --record-deadline opportunites.sqlite3 "<URL exacte de la fiche>" "<YYYY-MM-DD>"
uv run --locked meeopportunity-core --list-stored opportunites.sqlite3 --page-type job_offer --known-deadline --exclude-expired
```

La première commande met à jour uniquement l’échéance d’une fiche déjà stockée. La seconde affiche les fiches d’offres dont la date est connue et non dépassée. La liste complète reste accessible via `--list-stored` pour revoir les liens et les dates inconnues. Ces commandes utilisent la base locale et ne consomment aucun crédit SerpApi.

## Valider une collecte réelle

Avec `SERPAPI_API_KEY` défini, lance deux fois la même requête dans une base de validation neuve. Cet essai envoie deux requêtes à SerpApi et peut consommer jusqu’à deux crédits.

```powershell
$validation = Join-Path ([IO.Path]::GetTempPath()) ("meeopportunity-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $validation | Out-Null
$database = Join-Path $validation "opportunites.sqlite3"
$journal = Join-Path $validation "collectes.jsonl"
$query = "funded PhD environmental science site:euraxess.ec.europa.eu"

1..2 | ForEach-Object {
    uv run --locked meeopportunity-core $query --max-queries 1 --database $database --run-log $journal
    if ($LASTEXITCODE -ne 0) { throw "La collecte $_ a échoué." }
}
Get-Content $journal
uv run --locked meeopportunity-core --list-stored $database
```

Le journal doit contenir deux entrées `success`. Compare les URL des deux réponses avec le catalogue stocké. Un lien déjà vu doit apparaître une seule fois, et une nouvelle annonce peut augmenter le total. Le test automatisé `tests/test_core_workflow.py` reproduit ce parcours avec des réponses simulées et vérifie l’intégrité et la lisibilité de la base restaurée.

## Licence

Le Core est distribué sous [licence Apache 2.0](LICENSE). Les droits sur les données collectées dépendent de chaque source.

## Participer

- [Guide de contribution](CONTRIBUTING.md)
- [Code de conduite](CODE_OF_CONDUCT.md)
- [Politique de sécurité](SECURITY.md)
- [Journal des changements](CHANGELOG.md)
