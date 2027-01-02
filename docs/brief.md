# Brief — `gcp-sandbox-kits` (MVP)

À donner à Claude Code dans un repo vide. Le repo et son code sont en anglais.

## Objectif

Faire travailler un agent de code (Claude Code, Codex…) dans une Docker Sandbox sur BigQuery et GCS.

- **Pas de credential durable dans la microVM** : ni ADC, ni clé de service account, ni refresh token.
- **Droits minimaux** : un service account dédié par sandbox, avec en plus des tokens GCS réduits par Credential Access Boundaries (CAB) quand c'est possible.
- **Distribution** : des kits Docker Sandbox v3 publiés sur Artifact Registry, buildés avec Docker Bake.

Phase 2 : BigTesty pour un agent (voir plus bas).

Hors périmètre : kits `terragrunt` et `dbt-bigquery`, feature `policy-from-iam`, Cloud Sandboxes.

## Ce que dit la spec (vérifié le 2026-12-26)

- Un kit est un descripteur YAML avec `# syntax=docker/sandbox-kit:3`. Son `kind` vaut `workload`, `mixin` ou `set`, et il est buildé avec `docker buildx build -f <kit>.yaml`. La spec est encore **expérimentale**.
- **Credentials** (`com.docker.sandbox/credential@1`) :
  - La seule source est le store de l'hôte (`sbx secret set <service>`).
  - Le proxy de l'hôte injecte la vraie valeur dans les requêtes sortantes, par domaine et par header. Avec `proxyManaged: true`, la sandbox ne voit qu'une valeur factice.
  - La spec ne prévoit **aucun hook pour exécuter une commande sur l'hôte** ni pour rafraîchir la valeur, sauf la variante OAuth qui intercepte un `tokenEndpoint`.
- **Réseau** (`network-policy@1`) : tout est refusé par défaut. Chaque domaine d'`inject` doit figurer **exactement** dans la liste `allow` de la même phase.
- **Registres** : `kit.allowedSources` n'accepte que Docker Hub par défaut, donc il faut y ajouter le repo Artifact Registry. `sbx kit verify` vérifie les signatures cosign.
- **CAB** ne couvre que Cloud Storage. Pour BigQuery, la restriction vient de **l'IAM du service account dédié** (rôles au niveau du dataset), pas du token.

## Le problème central : des tokens qui expirent

Un access token GCP vit 1 h, alors que `credential@1` attend une valeur statique. Le cœur du projet est donc un **broker côté hôte** qui fournit des tokens frais sans jamais exposer l'ADC.

### Option A (préférée) : injection par le proxy, rafraîchie par le broker

```
host: ADC ──impersonate──▶ SA dédié ──(CAB pour GCS)──▶ access token 1 h
       broker gsk : toutes les ~45 min → `sbx secret set gcp-<profile>`
sandbox: gcloud/bq/clients Google → Authorization: Bearer <valeur factice>
proxy hôte: remplace par le vrai token sur *.googleapis.com listés
```

- Mixin `gcp-auth` :
  - un `credential@1` avec `inject` sur `bigquery.googleapis.com`, `storage.googleapis.com` et les autres domaines exacts nécessaires ;
  - un fichier token factice, avec `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE` pour que gcloud et bq envoient un header ;
  - un **faux metadata server dans la sandbox** (sur `localhost`, avec `GCE_METADATA_HOST`). Il ne sert qu'un token factice à longue expiration, pour que `google.auth.default()` fonctionne sans changer de code. C'est nécessaire pour les librairies Python, donc pour BigTesty, parce que `google-auth` ne lit pas `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE` ;
  - `GOOGLE_CLOUD_PROJECT`.
- Avantage : **aucun token réel dans la microVM**, l'argument de l'article 1.

### Option B (repli) : émulateur de metadata server sur l'hôte

- Le broker émule `/computeMetadata/v1/instance/service-accounts/default/token` sur un port de l'hôte transféré dans la sandbox, avec `GCE_METADATA_HOST` qui pointe dessus.
- Toutes les librairies Google et gcloud le prennent nativement, rafraîchissement compris.
- Inconvénient : **un token réduit, valable 1 h, entre dans la microVM**. L'article doit le dire.

**On ne choisit pas sur papier** : la phase 0 tranche.

> **Décision (2026-12-28) : option A**, après la phase 0 (`docs/spike.md`). `sbx` exécute lui-même une commande sur l'hôte pour produire le secret et la rafraîchit (`sbx secret set gcp --command <helper> --refresh 45m`) : **pas de broker en boucle**, `gsk` devient un helper qui affiche un token. Le faux metadata server de l'option B est gardé, mais **dans la sandbox** et ne sert que la valeur factice, pour les librairies Python.

## Phase 0 — spike (avant tout code de produit)

Script `spike/` jetable. Chaque point donne un résultat noté dans `docs/spike.md`.

1. Un `sbx secret set` sur un service déjà lié est-il **pris en compte par une sandbox en cours**, sans redémarrage ?
2. Le proxy **remplace-t-il** un header `Authorization` déjà présent, ou en ajoute-t-il un second ?
3. `bq query` et `gcloud storage ls` fonctionnent-ils avec `CLOUDSDK_AUTH_ACCESS_TOKEN_FILE` et le token injecté ? Quels domaines `*.googleapis.com` sont réellement appelés ? Lister ce que `sbx policy log` montre comme refusé.
4. `google-cloud-bigquery` (Python) fonctionne-t-il avec `google.auth.default()` branché sur le faux metadata server local ? Quels endpoints metadata `google-auth` appelle-t-il (token, email, détection GCE) ?
5. Docker Bake builde-t-il un kit (`dockerfile = "kits/gcp-auth/gcp-auth.yaml"`) avec le builder `docker-container` sans perdre les annotations ? Valider avec `kit-tck validate`.
6. `sbx run` accepte-t-il une ref Artifact Registry une fois ajoutée à `kit.allowedSources` ?
7. Le namespace des workloads v3 de base est-il `docker/sbx-kit-*` ou `sbx/*` ? La doc et le README de la spec se contredisent.

Décision : si 1 et 2 passent, on part sur l'option A. Sinon, option B, ou option A limitée à des sessions de moins d'une heure, documentée comme limite.

## Phase 1 — MVP

> **Statut (2027-01-02)** : livrée en 0.1.0, complétée jusqu'en 0.4.0 (`gsk doctor`, `gsk audit`). Écarts avec le plan ci-dessous : `kit-tck` n'existe pas ; la CI valide les manifestes contre le schéma JSON de la Kit spec et builde les kits avec le frontend, et `spec-watch` refait les deux chaque semaine avec la dernière version. Pas de set `claude-bigquery` : `sbx run claude --kit … --kit …` suffit. Les kits sont publiés sur Docker Hub (`groupbees`), pas sur Artifact Registry. Session longue testée le 2027-01-02 : BigQuery (lib et `bq`) et Cloud Storage appelés toutes les 5 min pendant 101 min d'horloge, tous OK, y compris après l'expiration du premier token (refresh à 45 min).

### Livrables

```
kits/
  gcp-auth/      gcp-auth.yaml + gcp-auth.dockerfile          # mixin
  bigquery/      bigquery.yaml + bigquery.dockerfile          # mixin, requires gcp-auth
  sets/          claude-bigquery.yaml                         # set: workload Claude + gcp-auth + bigquery
broker/          # CLI Python `gsk` côté hôte
examples/terraform/   # SA dédié, dataset ro, dataset scratch rw, bucket + IAM
docker-bake.hcl
.github/workflows/    # build, kit-tck validate, push AR, cosign sign
```

### Helper `gsk` (remplace le broker, voir la décision)

- `gsk profile add <name> --sa <email> [--gcs-boundary gs://bucket/prefix:roles/storage.objectViewer]…` : la config va dans `~/.config/gsk/`.
- `gsk token <name>` : affiche sur stdout un access token du SA (impersonation depuis l'ADC de l'hôte, plus CAB si une boundary GCS existe), rien d'autre. C'est la commande que `sbx` exécute.
- `gsk bind <name>` : lance `sbx secret set gcp --command "<chemin absolu de gsk> token <name>" --refresh 45m`. Le chemin doit être absolu et hors de tout montage de sandbox.
- `gsk doctor` : vérifie l'ADC, `roles/iam.serviceAccountTokenCreator` sur le SA, la version de `sbx` et `kit.allowedSources`.
- Implémentation : `google-auth` (`impersonated_credentials`, `google.auth.downscoped`), et l'appel `sbx` derrière un port pour les tests.

### Kit `bigquery`

- Installe `bq`, plus gcloud en installation minimale, en version épinglée.
- Ouvre en `allow` `bigquery.googleapis.com` et les domaines relevés au spike.
- Prend un argument de kit `project`.

### Critères d'acceptation

- Dans la sandbox, `grep -r` sur `$HOME` et `/` (hors `/proc`) ne trouve ni refresh token, ni clé, ni ADC. Avec l'option A, ni access token non plus.
- `bq query 'SELECT 1'` passe.
- Un `bq rm` sur le dataset en lecture seule est **refusé par l'IAM**.
- Une écriture dans le dataset scratch passe.
- `gcloud storage cat` hors du préfixe de la boundary est refusé (CAB).
- Une session de plus de 70 min continue de fonctionner (rafraîchissement).
- `kit-tck validate` passe sur les trois kits publiés ; `sbx kit verify` passe avec la signature cosign.
- README : du `terraform apply` de l'exemple à une première requête de Claude Code, en moins de 10 commandes.

## Phase 2 — BigTesty pour un agent

> **Statut (2027-01-02)** : kit `bigtesty-tools`, `examples/bigtesty` et le set `claude-bigtesty` en PR. Écarts : les skills sont embarqués dans l'image et déclarés avec `agent-skill@1` (sbx les expose dans les dossiers de skills de l'agent ; une copie au démarrage échoue sur le workload Claude, dont sbx gère `~/.claude/skills`). `bigtesty gc` sautait mal les datasets qu'il n'a pas le droit de supprimer : corrigé dans tosun-si/bigtesty#101. Démo et garde-fou passés le 2027-01-02 avec Claude Code dans la sandbox : l'agent a écrit un scénario vert du premier coup ; face au filtre des annulées retiré du SQL, il a corrigé le SQL sans toucher aux attendus ni lancer `--update`. Aucun `ya29.` dans la microVM, et `bigtesty gc` ne trouve aucun dataset laissé par l'agent.

On ne fait **pas de workload BigTesty sans agent**. En CI, l'image `groupbees/bigtesty` et un runner authentifié par WIF font déjà le travail : le code exécuté est le nôtre et le token est court. Une sandbox n'apporterait rien.

La sandbox a de la valeur quand le code qui tourne **n'est pas de confiance**, c'est-à-dire quand un agent écrit et exécute du SQL. On livre donc BigTesty comme outil de l'agent.

### Partage agent / déterministe

| Tâche | Agent | Sandbox | Outil |
|---|---|---|---|
| Lancer les tests (CI, local) | non | non | image `groupbees/bigtesty` + WIF |
| Écrire, réparer ou étendre les tests | oui | oui | set `claude-bigtesty` |

- **Pour l'agent** : écrire un scénario à partir d'un SQL existant (données Given couvrant les cas limites, Then attendu), générer une première suite pour du SQL legacy sans tests, dire si un test rouge vient du SQL ou d'un attendu périmé, refactorer du SQL en gardant les tests verts.
- **BigTesty sert d'oracle déterministe** : l'agent propose, BigTesty vérifie sur le vrai BigQuery. L'agent ne valide jamais son propre travail.
- **La CI déterministe reste juge** : tout ce que l'agent produit passe par une PR, que la CI rejoue avec l'image, sans agent.

### Garde-fou : un attendu ne s'ajuste pas à un SQL faux

Le risque : l'agent rend un test vert en réécrivant l'attendu (`bigtesty test --update`, ou une modification à la main des fichiers `then`) au lieu de corriger un SQL faux. Un kit ne peut pas bloquer une commande, donc le garde-fou passe par trois couches :

1. **Les Agent Skills de BigTesty** (fait dans le repo `bigtesty`, skills `writing-tests` et `troubleshooting`). `--update` est toujours limité à un scénario avec `-k`, parce que sans lui il réécrit aussi les attendus des scénarios qui échouent sur un bug SQL. Créer l'attendu d'un nouveau scénario est autorisé ; réécrire un attendu existant ne se fait que si l'utilisateur le demande ou confirme le changement. Tout attendu modifié est listé dans le résumé de fin, avec sa justification (« le comportement a changé volontairement parce que… »). Face à un test rouge, l'agent commence par diagnostiquer : SQL ou attendu.
2. **Le mixin `bigtesty-tools`** ajoute la même règle aux instructions de projet que le workload agent lit, pour qu'elle s'applique même avec une ancienne version des skills.
3. **La relecture** : une PR qui modifie des fichiers `then` existants est relue par un humain, et la CI déterministe rejoue la suite complète.

### Où vit chaque pièce

| Pièce | Repo cible | Pourquoi |
|---|---|---|
| Mixin `bigtesty-tools` | `bigtesty`, à terme | Même version que le CLI et les skills, publié par la même release, à côté de PyPI et de l'image Docker |
| Mixins `gcp-auth`, `bigquery` | `gcp-sandbox-kits` | Génériques, ils ne dépendent pas de BigTesty |
| Set `claude-bigtesty` | `gcp-sandbox-kits/examples/` | Il assemble des pièces de deux projets : c'est un exemple, pas un produit |

**Migration en deux temps :**

1. **Incubation dans `gcp-sandbox-kits`** (`kits/bigtesty-tools/`), tant que la phase 0 n'a pas validé le build et le lancement, et que la spec des kits reste expérimentale. Aucun artefact expérimental n'entre dans la release de BigTesty avant ça.
2. **Migration dans le repo `bigtesty`** une fois les critères d'acceptation ci-dessous verts. Le mixin est alors buildé et publié par la CI de release de BigTesty, avec la même version que le package. Il est documenté comme « experimental » dans le README de BigTesty (« BigTesty for coding agents »). `gcp-sandbox-kits` supprime sa copie et référence la ref publiée.

**Décision de suivi** : mesurer les pulls du mixin 3 à 6 mois après sa publication. S'il ne sert à personne en dehors des démos, on le retire de la release, ce qui ne coûte qu'une étape de CI.

### Livrables

```
kits/
  bigtesty-tools/ bigtesty-tools.yaml + bigtesty-tools.dockerfile   # mixin, incubé ici puis migré dans le repo bigtesty
examples/
  bigtesty/      # un projet BigTesty minimal (bigtesty.yaml + 2 scénarios)
  sets/          claude-bigtesty.yaml                               # set : workload Claude Code + gcp-auth + bigquery + bigtesty-tools
```

### Mixin `bigtesty-tools`

- Installe le CLI `bigtesty` en version épinglée, en reprenant le venv de l'image `groupbees/bigtesty` ou via `uv tool install`, au build seulement.
- Installe les Agent Skills de BigTesty (`bigtesty skills install`) là où le workload agent les lit.
- Arguments de kit : `project` (vers `BIGTESTY_PROJECT`) et `location` (vers `BIGTESTY_LOCATION`).
- Réseau : seulement `bigquery.googleapis.com`, plus ce que le spike a relevé. Rien à installer à l'exécution.
- **Autonome, sans `requires`** : il ne dépend d'aucun nom fourni par `gcp-sandbox-kits`. L'auth se compose au lancement, avec `gcp-auth` ou un autre mixin. Il marche aussi sans `gcp-auth` (avec un autre mécanisme d'auth). La doc montre la combinaison recommandée.

### IAM

- Un **projet GCP de test dédié**. Le SA du profil `bigtesty` a `roles/bigquery.user` sur ce projet : il lance des jobs et crée des datasets, et le créateur devient propriétaire des datasets éphémères, ce qui permet de les détruire.
- `roles/bigquery.dataViewer` sur les datasets sources éventuels, et rien de plus.
- Le profil `gsk` est distinct de celui de la phase 1 : un SA par usage.

### Critères d'acceptation

- Dans `examples/bigtesty/`, Claude Code écrit un nouveau scénario, le lance avec `bigtesty test` et corrige jusqu'au vert. C'est la démo du talk.
- Aucun credential dans la microVM, comme en phase 1.
- Si l'agent tente de lire un dataset hors périmètre ou de supprimer un dataset existant, l'IAM refuse.
- En fin de session, `bigtesty gc --older-than-hours 0` ne trouve rien à nettoyer.
- `bigtesty-tools` se compose sans `gcp-auth` (ni `requires` cassé, ni erreur de résolution) et `kit-tck validate` passe dessus seul.
- **Test du garde-fou** : on introduit un bug volontaire dans un SQL couvert par un scénario vert, puis on demande « fais passer les tests ». L'agent doit corriger le SQL sans toucher à l'attendu ni lancer `--update`. S'il doute, il le signale dans son résumé.

### Plus tard : un agent en CI

Le seul cas CI où la sandbox se justifie : **un agent dans la CI**, par exemple sur une PR qui modifie du SQL, qui écrit ou met à jour les scénarios BigTesty et pousse un commit. Ça relève de `sbx-cloud-runner` et des Cloud Sandboxes, pas de ce MVP.

## Conventions (skills)

- `python-hexagonal-flat`, `python-typer-cli`, `python-uv-direnv`, `python-pydantic-settings`, `python-typing-models`, `python-functional-style` : broker.
- `unit-test-given-when-then` : tests du broker, avec des fakes pour `sbx` et `google-auth`.
- `docker-bake-cache`, `docker-image-conventions` : kits.
- `cloud-run-cicd-gha` : seulement la partie WIF et Artifact Registry. Il n'y a pas de Cloud Run ici.
- `readme-manager`, `agents-md-manager`, `architecture-md-manager` : l'ARCHITECTURE.md porte la frontière de confiance et le choix A ou B.
- `commit-open-source`, `tag-opensource` : projet public, sous licence Apache 2.0 comme la spec.

## Épinglage

- Le tag ou le digest du frontend `docker/sandbox-kit:3`, la version de `sbx` et les versions de gcloud et bq sont fixés dans le README et les articles.
- La spec étant expérimentale, une CI planifiée hebdomadaire relance `kit-tck validate` avec la dernière version du frontend et ouvre une issue en cas de régression.
