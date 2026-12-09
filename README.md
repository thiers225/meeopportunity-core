# MeeOpportunity Core

MeeOpportunity Core est un moteur Python de collecte et de traitement d’annonces d’opportunités à l’international. Le périmètre initial couvre les doctorats et les bourses doctorales.

**État du projet** — Le dépôt contient un premier connecteur SerpApi, une normalisation minimale, la déduplication par URL et une commande de démonstration. Le pipeline de collecte reste à intégrer.

## Rôle du Core

Le pipeline prévu part de requêtes planifiées. Il découvre les annonces via SerpApi, les API officielles et les flux RSS, extrait les informations dont la collecte est autorisée, puis classe, normalise et déduplique les résultats avant le contrôle qualité. SerpApi sert à découvrir les annonces. La vérification s’appuie sur les sources originales.

- Conserver l’URL originale, le fournisseur et l’horodatage de collecte. Privilégier la source institutionnelle.
- Dédupliquer par URL canonique, puis rapprocher les annonces par titre, organisation et lieu. Soumettre les cas ambigus à une revue.
- Signaler les échéances inconnues et distinguer les annonces actives, expirées et retirées. Distinguer un financement non précisé d’une annonce non financée.
- Journaliser les collectes, permettre leur relance sans créer de doublons et respecter les droits de collecte, de stockage et de redistribution propres à chaque source.

## Exécuter le squelette

Avec Python 3.12 ou supérieur et `uv`, exécuter depuis la racine de ce dépôt. L’option `--python 3.12` sélectionne la version minimale déclarée dans `pyproject.toml`.

```sh
uv run --python 3.12 meeopportunity-core
```

La commande affiche `Hello from meeopportunity-core!`.

## Licence

Le Core est distribué sous [licence Apache 2.0](LICENSE). Les droits sur les données collectées dépendent de chaque source.

## Participer

- [Guide de contribution](CONTRIBUTING.md)
- [Code de conduite](CODE_OF_CONDUCT.md)
- [Politique de sécurité](SECURITY.md)
- [Journal des changements](CHANGELOG.md)
