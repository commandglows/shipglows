# Audit Log

> Audit freshness uses `skills/references/audit-cadence-matrix.json`. New traffic-first audit records should include `domain: <matrix-id>` and keep `date`, `overall`, `issues`, and `scope`; historical table and alias-based records remain readable by the cadence checker.

| Date | Scope | Design | Copy | SEO | GTM | Translate | Deps | Perf | Code | Issues |
|------|-------|--------|------|-----|-----|-----------|------|------|------|--------|
| 2026-04-28 | project | — | — | — | — | — | — | — | C | 0 critical / 2 high fixed / 2 high open / 2 medium open |
| 2026-04-29 | file: local/dev-tunnel.sh | — | — | — | — | — | — | — | B | 0 critical / 3 high fixed / 3 medium fixed / 1 high open |
| 2026-04-29 | project | — | — | — | — | — | — | B | — | 0 critical / 2 high fixed / 2 medium fixed / 1 high open / 1 medium open |

🟢 [ShipGlows] audit: Translate public site French locale | date: 2026-06-11 | overall: accepted | issues: main routes translated; skill Markdown intentionally remains English for agent contract reliability | scope: site
🟠 [ShipGlows] audit: Site design tokens | date: 2026-06-12 | overall: D | issues: 3 high / 4 medium | scope: site
🟠 [ShipGlows] audit: Dependency health for site | date: 2026-06-20 | overall: C | issues: 2 high / 1 moderate / 1 low / 1 major upgrade | scope: site
🟡 [ShipGlows] audit: Dependency health for tui | date: 2026-06-20 | overall: C | issues: 1 missing lockfile / 1 unpinned toolchain / 1 proof gap | scope: tui
🟠 [ShipGlows] audit: DevServer startup latency | date: 2026-07-17 | overall: D | issues: 2 high / 2 medium | scope: CLI startup and environment shortcuts | id: perf-devserver-startup-2026-07-17
🟡 [ShipGlows] audit: Workflow docs tidy, lot D2 delivered | domain: workflow-tidy | date: 2026-10-20 | overall: partial | issues: 67 delivered docs, 101 done TASKS rows and 6 closed BUGS rows removed in b724971e; 41 living pointers repaired; 52 archived and 84 dormant items remain for lots D1/D3 | scope: shipglows_data/workflow | next_due: 2026-12-19
🟢 [ShipGlows] audit: Workflow docs tidy, full pass | domain: workflow-tidy | date: 2026-11-28 | overall: done | issues: 123 workflow docs deleted (delivered specs, closed bugs, raw conversations, legacy archives/ tree) plus 1 technical proof doc; 4 done TASKS rows, 8 closed BUGS rows and 7 TEST_LOG sections removed; 26 dormant docs resumed as TASKS rows; 8 contract tests decoupled from delivered specs; recovery commit 9e2e3ee8; 15 dormant and 25 test-pinned items remain | scope: shipglows_data/workflow | next_due: 2027-01-27

## 2026-12-22 — Vérification des 34 documents actifs de Core

Point de départ 4e0c005a. Les numéros reprennent l’inventaire initial des 52 fichiers. Les contrôles Linux utilisent Ubuntu sous WSL avec les sources Git en LF dans un dossier temporaire. Aucun accès aux comptes, installation, push ou déploiement.

### Huit suivis résolus et deux sources réorientées

- 2 et 22. PowerShell géré 7.6.5, 47 assertions, 27 scripts et modules analysés sans erreur. Synchronisation publique Claude, Codex et Gemini vérifiée sur 46 éléments, sans réparation. Contrats de préparation et de Search Console, 21 tests réussis au total.
- 9. Guide Git trouvé dans le sitemap de production. Les deux pages répondent en HTTP 200 avec leur titre localisé. Liens dans la spec public-git-persistence-positioning-and-article.
- 30 et 31. L’article conserve la conversation et l’audit comme sources dans la feuille de route éditoriale. Publication et anonymisation restent à faire. Le suivi technique distinct reste dans TASKS.
- 36 et 37. Tests Flox 22/22 et initialisation du suivi 15/15. Le redémarrage Flutter avec Convex avait aussi été confirmé le 5 mai.
- 46 et 48. Suppression d’environnement avec protection des processus hors périmètre et refus en cas de redémarrage continu. Préparation Windows en échec simulé avec sortie 1, cause, destination et clone préservés.
- 50. Fonction Windows installée identique au dépôt. Onze scénarios réussis sur chaque copie avec fournisseurs simulés, dont le refus d’une version inchangée.

### Onze documents de conception et de recherche encore actifs

- 1. Best Fried Chicken, cinq fichiers examinés par le validateur Atlas. Douze éléments, aucune liaison, 24 lacunes et deux avertissements, aucun conflit ni orphelin. Matérialiser les liens avec le pilote et conserver le contrôle navigateur.
- 3. La conservation de l’historique existe. Vérifier explicitement les sept cas de la spec, notamment la sélection ambiguë, le refus des doublons en préparation et la redirection au démarrage.
- 5. Contrats locaux vérifiés. Autorisation OAuth Desktop et essai réel du profil Search Console encore requis.
- 7. Sept scénarios documentés après routage manuel de l’audit mixte. Six tests Python réussis et un ignoré faute de Bun. Vérifier les consommateurs restants.
- 8 et 16. Le guide Git ne prouve pas l’équivalence de toutes les promesses publiques. Revoir les pages bilingues. Les modes dark et light sont présents dans theme.config.ts et les réponses publiques. Tester bascule, persistance et rendu mobile.
- 12. Sur 25 racines Git voisines ou locales, 21 ont un workflow local. Qualifier chrome-brat, shipglows-analytics-engine, shipglows-private et shipglows-window-engine avant toute migration. La présence d’un dossier ne prouve pas la conformité.
- 18. Voir 40 et 41 pour les deux parcours TUI.
- 21. Le contrat Ubuntu exclusif contredit les parcours Windows et Termux maintenus. Ne restreindre aucune plateforme sans décision de portée.
- 27 et 28. Une décision commune reste nécessaire pour la conservation, l’export privé et la restauration des conversations. Aucun export effectué.

### Treize bugs encore actifs

- 35 et 38. Rejouer le callback Blacksmith distant et le redémarrage d’un tunnel actif. Les 28 tests simulés SSH passent, y compris les ordres d’arguments autour de -L.
- 39. Le journal décrit une tentative de correction. Confirmer la saisie du nom et la touche Entrée dans un terminal interactif.
- 40 et 41. Sous Node 24, la fixture du tableau de bord filtrée sur beta restitue uniquement sa spec, sa tâche et son audit. Bun absent. Contrôler sur téléphone et données réelles.
- 42. Repli ACP consigné. Vérifier le chargement Avante et la classification avec Codex.
- 43 et 44. Simulation Termux locale 8/8 après ajout de ln au PATH isolé du test. Tester sur Android les entrées locale et publique sans root.
- 45. Le double de Git omettait le séparateur -- et confondait URL et destination. Trois scénarios réussis sous Git Bash et Ubuntu après correction. Le clonage réel puis le démarrage explicite restent à vérifier.
- 47. Confirmer la version WinGlowz effectivement publiée et les sélecteurs en navigateur avant toute nouvelle livraison.
- 49. Observer l’arrêt Flutter et les journaux détachés lors de transitions réelles en session gérée.
- 51. Faire confirmer la réactivité perçue dans Rio ou Herdr.
- 52. Neuf tests du callback Readwise passent. L’échange OAuth et la session réelle restent à vérifier.

## 2026-12-22 — Seconde passe sur les 24 documents actifs

Base f80b7b4c. Les numéros ci-dessous restent ceux de l’inventaire d’origine. Huit suivis sortent du registre actif sans suppression de documents.

### Vérifications et décisions documentées

- 3. Contrôle commun avant création, préparation et démarrage. Sept cas relus dans la doctrine, 17 tests des trois points d’entrée réussis. Une ambiguïté interdit d’écrire dans un chantier supposé.
- 5. Le profil Google existant est autorisé en lecture seule. Les propriétés, sitemaps et performances du 1er au 7 décembre répondent pour ShipGlows. Douze tests hors ligne passent. Les nouveaux profils de test ont une autorisation réservée au propriétaire. Le fichier existant hérite aussi des droits du système et des administrateurs Windows. Aucun changement de permissions appliqué.
- 7. Le tableau de bord de statut utilise la projection commune. Correction de la note précédente, le test Python ignoré dépendait des données IANA. Sept tests sur sept passent sous Ubuntu. Les lecteurs Python et TypeScript concordent sur 12 lignes comparées sous Node 24, y compris preuve absente et projet suspendu. L’interface Flutter est hors périmètre de cette validation.
- 16. Huit pages publiques vérifiées dans Chromium à 360 px. Changement de couleur du titre, persistance du mode clair et retour au sombre confirmés en français et anglais. Aucun débordement horizontal constaté.
- 21. Le projet de restriction à Ubuntu 24.04 est remplacé par le contrat effectif d’août. La régression full-installer-paths passe sur Ubuntu WSL.
- 27. Étude rattachée à l’exploration 28. La branche dédiée est déjà choisie, les règles de rétention et de restauration ne le sont pas.
- 39. La liste courte consommait seulement la première touche. Le correctif 3126e5ff attend Entrée pour les dossiers. Cinq scénarios pseudo-terminal réussis. Deux noms confirmés dans la liste longue avec fzf.
- 47. Sur https://shipglows.com/shipglows, sélection Windows, mode local, mode complet et retour Unix vérifiés sans exécuter les commandes. Le choix du mode Windows se fait maintenant dans l’installateur.

### Ce qui reste ouvert

- 1. Les deux entrées du pilote Best Fried Chicken sont arrêtées au registre. Le chaînage des 12 éléments et la preuve fonctionnelle demandent une intervention sur ce projet distinct.
- 8. Les titres de la documentation et des tarifs ont été comparés sur les huit pages. Revoir la formulation « vérité business » et les promesses des fiches de compétences dans le dépôt du site.
- 12. Trois racines ont un dossier de données sans workflow et le moteur window n’a pas ce dossier. Le statut d’exception des quatre racines reste à établir avant migration. Aucun contenu privé consulté.
- 18, 40 et 41. Le lecteur de cycle de vie est vérifié séparément. La navigation sur téléphone et l’activité réelle nécessitent encore un terminal cible.
- 28. Définir les exclusions, la rétention et la preuve de restauration. Aucune conversation exportée.
- 35 et 38. Test réel attendu sur Blacksmith distant et sur le redémarrage d’un tunnel SSH actif.
- 42. Le module Avante concerné relève du profil Neovim externe. La classification reste à reproduire avec le fournisseur.
- 43 et 44. Les deux installations Termux attendent une preuve sur appareil Android.
- 45. La commande de clonage puis de démarrage réel reste distincte des trois scénarios simulés validés au passage précédent.
- 49. Les tests Windows de délai d’arrêt et de flux détachés passent. Le parcours Windows → Web → Windows reste à observer sur une session gérée.
- 51. L’acceptation humaine de la réactivité dans Rio ou Herdr reste requise.
- 52. Neuf tests Readwise réussis. La connexion réelle reste différée à la demande de l’opératrice. Aucun nouvel essai de connexion lancé.

## 2026-12-22 — Revue des 16 suivis restants

Numéros du relevé initial de 52 documents. Une clôture pour parcours remplacé. Le contrôle documentaire retrouve 15 dossiers ouverts, dont 10 bugs.

- 1. Core 941cae4f découvre la fiche produit. Les 17 tests Atlas passent. Best Fried Chicken f742f74 relie 25 éléments par 55 liens, avec 0 lacune contre 24 auparavant. Cinq sélecteurs vérifiés dans les sources. La session gérée refuse le démarrage sans déclaration backend. Le rendu et le parcours de commande restent à valider après confirmation de la cible de développement.
- 8. ShipGlows App 76defab8 reformule les pages en français et anglais. Les 46 fiches ont les trois champs attendus. Reste à vérifier les promesses et le rendu.
- 12. Les quatre dépôts sont indépendants. chrome-brat, shipglows-analytics-engine et shipglows-private manquent de workflow. shipglows-window-engine manque de dossier de données. Adoption à décider dans chaque dépôt.
- 18, 40 et 41. Core 8f966118 corrige la sélection Windows et filtre les tâches avant la limite d’affichage. Lecture sur 84 spécifications, 54 tâches et 7 audits. Les 16 tests du tableau de bord passent sous Node avec adaptation de bun:test. Navigation et activité sur téléphone encore attendues.
- 28. Proposition de synthèses manuelles par projet, exclusions et revue à 30 jours. Décision et essai de restauration sur données fictives encore requis. Aucun historique collecté.
- 35. Exécution distante Blacksmith à confirmer.
- 38. Redémarrage réel du tunnel SSH à observer sur une session dédiée.
- 42. Le contrat partagé couvre la persistance. La classification des conversations ponctuelles dans Avante reste à reproduire.
- 43 et 44. Sous Ubuntu WSL, 65 contrôles de sélection du mode et 8 contrôles Termux passent, ainsi que le lancement simulé du tunnel. Script publié identique au script local après normalisation des fins de ligne. Aucun téléphone connecté et aucun Termux sur l’émulateur disponible.
- 45. Clôturé pour remplacement du parcours par 41ffd815. Clonage Git réel sur dépôt synthétique local sous WSL, synchronisation du registre et résolution du chemin exact confirmées. Le projet reste à initialiser comme prévu. Aucun lancement distant testé.
- 49. Parcours Windows → Web → Windows encore à observer sans interrompre une session existante.
- 51. Appréciation humaine de la réactivité dans Rio ou Herdr attendue.
- 52. Connexion Readwise différée selon la décision existante. Aucun compte sollicité.

## 2026-12-22 — Revue des 15 suivis avec Luna

- 1. Best Fried Chicken, 46 tests locaux réussis. Parcours rendu et superposition Atlas en attente de cible de développement vérifiée.
- 8. Les 46 fiches ont une correspondance nominale. Trois fiches corrigées dans f24888d2. Relecture restante et rendu à vérifier.
- 12. Ordre de migration documenté après contrôle des fichiers racine des quatre dépôts hors périmètre. Aucun changement dans ces dépôts.
- 28. Restauration expérimentale de deux résumés fictifs après clonage et cinq refus attendus. Aucune conversation lue. Conservation à décider.
- 18, 40, 41, 43 et 44. Preuves sur téléphone encore nécessaires pour le terminal et les installations.
- 35, 38, 42 et 49. Aucune nouvelle preuve pour Blacksmith distant, redémarrage SSH, fournisseur Avante ou changement de cible Flutter. Sessions existantes préservées.
- 51 et 52. Retour humain Rio ou Herdr en attente et connexion Readwise différée.

Aucun critère de clôture supplémentaire satisfait. Les 15 suivis restent ouverts.

## 2026-12-22 — Décisions appliquées aux 15 suivis

- 42 et 51. Classement Avante abandonné et ouverture du menu acceptée par Diane. Voir 5f7e5d3e et 92a0f22e.
- 28. Sauvegarde abandonnée, sans export ni suppression. Vérifier à chaque jalon la décision, ses raisons, les preuves et la suite dans le corpus du projet.
- 12. Périmètre terminé pour Analytics seul, 82a55d6. Gouvernance du registre dans Core, Chrome BRAT hors périmètre et Window archivé.
- 1 et 52. Tous les essais Best Fried Chicken et la connexion Readwise sont reportés. Aucun lancement.
- 8. Sur le serveur Astro géré, 58 réponses HTTP 200 avec titre, dont 46 fiches. Session créée puis arrêtée. Revue sémantique et présentation mobile encore partielles.
- 18, 40, 41, 43 et 44. Séquence de recette sur smartphone dans la spécification TUI. Sous Ubuntu WSL, extraction Git isolée, 8 contrôles Termux et 65 contrôles de sélection du mode réussis. Téléphone physique requis.
- 38. Les 28 scénarios isolés de tunnel-lib passent, dont la cible après -L. Reste le redémarrage réel sur tunnel jetable.
- 35. Blacksmith nécessite une connexion distante autorisée. Aucun compte sollicité.
- 49. Les contrôles Windows devserver-flutter-stop-budget et devserver-detached-streams passent. La transition Windows → Web → Windows reste à observer sur une cible gérée isolée.

## 2026-12-22 — Vérification finale du site et des essais isolés

- 8. Site clôturé localement dans 92cc4b9b. Six scénarios consignés, 62 routes à deux largeurs, génération et exclusion du studio réussies. Serveur de test arrêté et sorties supprimées.
- 35. Simulation du parcours Blacksmith et 31 contrôles OAuth réussis. Une connexion réelle reste nécessaire.
- 49. Intégration Windows du gestionnaire vérifiée sur projet jetable, démarrage puis extinction confirmés. La démo Analytics ne cible que le Web. Les projets Windows et Web arrêtés identifiés utilisent un backend distant. Aucun basculement de session existante.
- 18, 38, 40, 41, 43 et 44. Seul l’émulateur API 36 est disponible localement. Pas de téléphone physique ni de tunnel jetable avec autossh et serveur SSH. Les essais simulés restent distincts des critères réels.
- 1 et 52. Reports maintenus.
🟡 [shipglows] audit: Blitz | id: blitz-tools-cli-sec-20261226-tools-cli-tooling-security | date: 2026-12-26 | domain: security | scope: Confinement chemins junctions Windows, redaction secrets, SSRF, OAuth, sous-processus et proxy outils et CLI | coverage: partial | verification: pending | remaining: Execution differee des tests unitaires Python, PowerShell 5.1, Node et Bash sous mode local, et chantier dedie moteur blitz et pickle | overall: unknown | issues: unverified | source: blitz
🟡 [shipglows] audit: Blitz | id: blitz-tools-cli-sec-20261226-tools-cli-tooling-reliability | date: 2026-12-26 | domain: reliability | scope: Confinement chemins junctions Windows, redaction secrets, SSRF, OAuth, sous-processus et proxy outils et CLI | coverage: partial | verification: pending | remaining: Execution differee des tests unitaires Python, PowerShell 5.1, Node et Bash sous mode local, et chantier dedie moteur blitz et pickle | overall: unknown | issues: unverified | source: blitz
🟡 [shipglows] audit: Blitz | id: blitz-tools-cli-sec-20261226-tools-cli-tooling-code | date: 2026-12-26 | domain: code | scope: Confinement chemins junctions Windows, redaction secrets, SSRF, OAuth, sous-processus et proxy outils et CLI | coverage: partial | verification: pending | remaining: Execution differee des tests unitaires Python, PowerShell 5.1, Node et Bash sous mode local, et chantier dedie moteur blitz et pickle | overall: unknown | issues: unverified | source: blitz
🟡 [shipglows] audit: Blitz | id: blitz-docs-tidy-20261226-living-docs-and-readme-documentation-claims | date: 2026-12-27 | domain: documentation-claims | scope: README, docs techniques, cartes code-docs, frontmatters manquants et docs editoriales hors fichiers verrouilles | coverage: partial | verification: pending | remaining: Execution locale differee du metadata lint, graphe de dependances et tests de contrat sous mode local | overall: unknown | issues: unverified | source: blitz
🟡 [shipglows] audit: Blitz | id: blitz-docs-tidy-20261226-workflow-corpus-workflow-tidy | date: 2026-12-27 | domain: workflow-tidy | scope: Triage complet des 60 candidats tidy due, audit spec_delta_merge et inventaire 26 fichiers epingles | coverage: partial | verification: pending | remaining: Approbation operateur du dossier tidy-triage-2026-12-26, fusions et suppressions git rm apres tests locaux, et Capability Delta sur 2 specs | overall: unknown | issues: unverified | source: blitz
