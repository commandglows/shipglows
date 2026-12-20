---
id: flutter-crud-content
name: Flutter CRUD Content App
version: 1.2.0
app_type: flutter-mobile-web

match_keywords:
  - content
  - crud
  - carnet
  - health
  - gestion
  - flutter
  - mobile
  - entité
  - liste
  - édition

stack:
  framework: flutter
  sdk: ">=3.11.0"
  state_management: riverpod
  routing: go_router
  http: dio
  auth: clerk-native-android-bridge-plus-clerkjs-web
  storage: shared_preferences
  architecture: layer-first
  codegen: false

source_repo: https://github.com/dianedefores/shipglows-blueprint-flutter-crud-content

sources:
  - contentglowz_app
  - path: /home/claude/contentglowz/contentglowz_app
---

# Flutter CRUD Content App

## Performance prevention baseline

Apply the shared [Flutter engineering performance baseline](../../references/flutter-engineering-playbook.md#performance-prevention-baseline) from the first scaffold. Before generating screens, define one realistic business scenario (for example, open useful content, browse a growing collection, search or filter, and open an item) and identify which product targets must support it. Keep first useful content independent of optional initialization; use lazy collections and appropriately sized image decoding where the scenario needs them. Treat Web and native as separate targets. Use the audit playbook for measured performance work; optional external Flutter guides may inform details when available but their absence does not block the scaffold.

## App Anatomy

Application mobile/web de gestion de contenu avec :
- Authentification (Clerk, avec démo offline possible)
- Liste + détail + édition d'entités (CRUD)
- Offline queue (file de synchronisation)
- Shell adaptatif desktop/mobile
- Tour guidé in-app

Acteurs typiques : utilisateur connecté, administrateur.

Screens identifiés :
- Entry (splash + auth)
- Feed (liste, swipeable cards)
- Editor (détail + édition d'une entité)
- Calendar, Activity, History (vues secondaires)
- Onboarding (première visite)
- Settings, Integrations

## Stack

| Couche | Choix |
|---|---|
| Framework | Flutter 3.41+, Dart SDK ^3.11 |
| State management | Riverpod 3.x (`Provider`, `StateNotifierProvider`, `AsyncNotifierProvider`, `FutureProvider`) |
| Routing | GoRouter (shell route + auth guard redirect + `ChangeNotifier` refresh) |
| HTTP | Dio (raw, pas de retrofit) |
| Auth | Clerk identity, one application per product; hosted OIDC + PKCE via `shipglows_clerk_auth` |
| Backend/data | Convex functions through the official HTTP API |
| Storage | SharedPreferences (pas de Hive/Isar/SQLite) |
| Architecture | Layer-first (`core/`, `data/`, `presentation/`, `providers/`) |
| Codegen | Aucun (pas de freezed, json_serializable, riverpod_generator) |
| Error monitoring | Sentry (optionnel, via DSN) |

## Models

Tous les modèles sont écrits à la main (pas de codegen). Pattern :

```dart
class ContentItem {
  final String id;
  final String title;
  final String? description;
  final ContentStatus status;
  final DateTime createdAt;
  final DateTime updatedAt;

  const ContentItem({...});

  // copyWith avec flag clear pour les champs optionnels nullable
  ContentItem copyWith({..., bool clearDescription = false}) { ... }

  factory ContentItem.fromJson(Map<String, dynamic> json) => ...;
  Map<String, dynamic> toJson() => ...;
}
```

Types d'entités typiques du blueprint :
- Entité principale (celle qu'on CRUD)
- Énumérations de statut
- Modèle d'état d'accès (machine à états pour auth/boot)
- Modèle de session
- Modèle de cache offline

## Routes

Structure GoRouter :

```dart
final appRouterProvider = Provider<GoRouter>((ref) {
  final refreshListenable = _AppRouterRefreshListenable(ref);
  return GoRouter(
    refreshListenable: refreshListenable,
    redirect: (context, state) => _resolveRedirect(state, ref.read(appAccessStateProvider)),
    routes: [
      GoRoute(path: '/entry', builder: (_, __) => const EntryScreen()),
      GoRoute(path: '/editor/:id', builder: (_, state) => EditorScreen(id: state.pathParameters['id']!)),
      ShellRoute(
        builder: (_, __, child) => AppShell(child: child),
        routes: [
          GoRoute(path: '/feed', builder: ...),
          GoRoute(path: '/calendar', builder: ...),
          // autres screens protégés
        ],
      ),
    ],
  );
});
```

Guards :
- `redirect` global : mapping `AppAccessStage` -> target path
- ShellRoute wrapper pour nav rail (desktop) + bottom nav (mobile)
- Screens standalone : entry, auth, editor, onboarding

## Conventions

### Folder structure

```
lib/
  main.dart
  router.dart
  core/               # Infrastructure transverse
  data/
    models/            # 1 fichier par modèle
    services/          # API service (monolithique ou découpé)
    demo/              # Seed data
  l10n/                # Internationalisation
  presentation/
    screens/
      feed/            # 1 dossier par feature
      editor/
      ...
    theme/             # Theme system
    widgets/           # Shared widgets
  providers/           # Riverpod (monofile providers.dart ou découpé)
```

### Naming

| Élément | Convention | Exemple |
|---|---|---|
| Fichiers | snake_case | `feed_screen.dart` |
| Classes | PascalCase | `FeedScreen` |
| Providers | camelCase + `Provider` suffix | `authSessionProvider` |
| Notifiers | `*Notifier` or `*Controller` | `AuthSessionNotifier` |
| Routes | kebab-case, params avec `:` | `/editor/:id` |
| Modèles | 1 file = 1 class, snake_case file | `content_item.dart` |

### Screen pattern

```dart
class FeedScreen extends ConsumerStatefulWidget { ... }
class _FeedScreenState extends ConsumerState<FeedScreen> {
  @override
  Widget build(BuildContext context) {
    final items = ref.watch(itemsProvider);
    return items.when(
      data: (data) => ...,
      loading: () => const SkeletonLoader(),
      error: (e, _) => AppErrorView(error: e),
    );
  }
}
```

### Provider organization

Un seul fichier `providers.dart` pour tous les providers (monolithique ~6000 lignes). Les StateNotifier complexes peuvent être extraits dans leur propre fichier si nécessaire.

Patterns utilisés :
- `StateProvider` pour état simple (ex: offline queue revision)
- `StateNotifierProvider` pour état complexe avec méthodes
- `AsyncNotifierProvider` pour état async avec lifecycle
- `FutureProvider` / `FutureProvider.family` pour data read-once
- `ChangeNotifier` comme refresh listenable pour le router (pas de `ref.watch` dans redirect)

### Model pattern

- `const` constructors
- `copyWith()` manuel avec booléens `clear*` pour les champs nullable
- `fromJson()` / `toJson()` manuels
- Enums pour status/type

### Favicon et icônes de plateforme

Remplacer toutes les icônes par défaut du template Flutter (`web/favicon.png`, `web/icons/Icon-{192,512}.png`, `web/icons/Icon-maskable-{192,512}.png`, `android/app/src/main/res/mipmap-*/ic_launcher.png`, `ios/Runner/Assets.xcassets/AppIcon.appiconset/`, `windows/runner/resources/app_icon.ico`) à partir de la source maîtresse `shipglows_data/branding/assets/logo/favicon.svg` (ou `app-icon.png` `512x512`) selon `skills/references/project-favicon-contract.md`. Vérifier avec `python $SHIPGLOWS_ROOT/tools/project_favicon_audit.py project <repo>`.

## Theme

- Material 3 (`useMaterial3: true`)
- `ColorScheme.fromSeed()` avec couleurs depuis tokens
- `ThemeExtension<CustomPalette>` pour couleurs custom (canvas, surface, muted, border, heroGradient)
- Tokens générés depuis un fichier JSON (`app_theme_tokens.dart`)
- Breakpoints responsive : mobile 600, tablet 900, desktop 1200
- Police : Inter via Google Fonts
- 3 modes : system, light, dark + mode "app" (palette violette)

## States

Chaque screen gère systématiquement :
- **Loading** : `SkeletonLoader` (shimmer)
- **Empty** : message + CTA
- **Error** : `AppErrorView` (message + copie diagnostics)
- **Data** : contenu normal
- **Offline** : bannerie dans le shell (via `OfflineSyncBridge`)
- **Tour in-app** : overlay par-dessus le shell

### Auth state machine

```
signedOut → restoringSession → checkingBackend → checkingWorkspace
  → needsOnboarding | ready | apiUnavailable | bootstrapFailed | bootstrapUnauthorized
```

### Clerk universal contract (greenfield default)

Use Clerk across Web, Android, iOS, Windows, macOS, and Linux through
`shipglows-app-engine/flutter/services/shipglows_clerk_auth`: hosted sign-in with OIDC
Authorization Code + PKCE, a public client and the system browser (app-scheme
redirect on mobile, loopback on desktop). The package owns callback handling,
secure refresh-token storage, restore, revocation, and sign-out. Pass fresh
Clerk id_tokens to Convex (issuer, and audience = native client id); Convex
functions remain authoritative. Firebase Auth and Auth0 are retired (suite auth
lot 8).

Require signed-target proof for sign-in, refresh, restart restore, protected
Convex call, revocation, and sign-out on every launch platform.

### Existing Clerk Android contract (proved exception)

Use this contract only for an existing Flutter Android product whose Clerk path
is accepted or release-device proved:

- Do not make the beta `clerk_flutter` / `clerk_auth` packages the production
  Android auth owner unless the project explicitly accepts that risk.
- Pin `com.clerk:clerk-android-api` and expose only typed bridge operations:
  `initialize`, `signInWithGoogle`, `restoreSession`, `getFreshToken`, and
  `signOut`.
- Let the pinned SDK's manifest-registered callback component own OAuth return;
  do not add a competing `MainActivity` deep-link handler.
- Derive the Clerk mobile redirect from the pinned SDK manifest/source. With
  `clerk-android-api:1.0.36`, it is
  `clerk://<Clerk application id>.callback` (ContentGlowz:
  `clerk://com.contentglowz.app.callback`).
- Configure Clerk Native API, the exact Android application id, the CI release
  SHA-256 fingerprint, the derived redirect allowlist entry, and Google enabled
  for sign-in/sign-up before device testing. This is Clerk configuration; it is
  distinct from the SHA-1 Google requires only if an explicitly approved
  departure adopts its separate Credential Manager ID-token flow.
- Show progress and disable duplicate actions for initialize, restore, browser
  launch, callback completion, token retrieval, and sign-out. Never leave the
  entry screen with an unexplained pending state.
- Required device smoke: cold restore, one Google tap, browser/provider return,
  session activation, protected API call, restart restore, and sign-out. Record
  the APK commit and signing identity with the result.
- Record once per app: `auth_profile: browser-oauth (ShipGlows default)`, Gradle
  application id, pinned SDK version, SDK callback owner/URI, Clerk SHA-256,
  and tested release APK commit. Do not start implementation until this record
  is complete. Add Google SHA-1 only for an explicitly approved departure.

### Vie produit partagée (`shipglows_product_lifecycle`)

Pour une app produit adossée à un site Astro ShipGlows (`.shipglows.product-updates.json`), brancher la vie produit via la façade unique `shipglows_product_lifecycle` (`flutter/bundles/shipglows_product_lifecycle` : `ShipglowsProductLifecycle`, `ShipglowsProductLifecycleConfig`, `ShipglowsProductLifecycleSettingsSection`) plutôt que câbler séparément `shipglows_updates`, `shipglows_user_feedback` et `shipglows_updater`. L'updater desktop/Android se branche via l'adaptateur optionnel `updaterAdapter` (`CallbackProductLifecycleUpdaterAdapter`), ce qui garde les builds iOS sans plugin d'auto-mise à jour. Les alertes de statut et commentaires modérés (RF-UPV-01/02) restent opt-in (`enableRoadmapNotifications`, `enableRoadmapComments`). Vérifier la parité de version entre `pubspec.yaml` et les nouveautés publiées du site avec `shipglows-product-audit site <repo>`.

## États d'implémentation manquants

Ce blueprint ne couvre pas encore :
- [ ] Tests (pattern: 1:1 avec source, `flutter_test`, pas de mock framework dédié)
- [ ] CI/CD (Blacksmith pour APK, Vercel/Netlify pour web)
- [ ] Localisation avancée (actuel: custom template en/fr, pas ARB/slang)
- [ ] Upload de fichiers
- [ ] Notifications push
