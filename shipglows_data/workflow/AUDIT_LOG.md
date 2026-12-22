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
