# Kits of gcp-sandbox-kits. Build: docker buildx bake -f docker-bake.hcl
# Publish: REGISTRY=docker.io/groupbees docker buildx bake -f docker-bake.hcl --push
# The kit frontend needs a docker-container builder (the docker driver drops the descriptor annotations).

variable "REGISTRY" {
  default = "docker.io/groupbees"
}

variable "VERSION" {
  default = "dev"
}

# Registry cache, e.g. CACHE_REPO=europe-docker.pkg.dev/<project>/<repo>; no cache when empty.
variable "CACHE_REPO" {
  default = ""
}

group "default" {
  targets = ["gcp-auth", "bigquery", "bigtesty-tools"]
}

target "_kit" {
  platforms = ["linux/amd64", "linux/arm64"]
  attest    = ["type=provenance,mode=min"]
}

target "gcp-auth" {
  inherits   = ["_kit"]
  context    = "kits/gcp-auth"
  dockerfile = "gcp-auth.yaml"
  tags       = ["${REGISTRY}/sbx-kit-gcp-auth:${VERSION}"]
  cache-from = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-gcp-auth:buildcache,ignore-error=true"]
  cache-to   = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-gcp-auth:buildcache,mode=max"]
}

target "bigquery" {
  inherits   = ["_kit"]
  context    = "kits/bigquery"
  dockerfile = "bigquery.yaml"
  tags       = ["${REGISTRY}/sbx-kit-bigquery:${VERSION}"]
  cache-from = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-bigquery:buildcache,ignore-error=true"]
  cache-to   = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-bigquery:buildcache,mode=max"]
}

target "bigtesty-tools" {
  inherits   = ["_kit"]
  context    = "kits/bigtesty-tools"
  dockerfile = "bigtesty-tools.yaml"
  tags       = ["${REGISTRY}/sbx-kit-bigtesty-tools:${VERSION}"]
  cache-from = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-bigtesty-tools:buildcache,ignore-error=true"]
  cache-to   = CACHE_REPO == "" ? [] : ["type=registry,ref=${CACHE_REPO}/sbx-kit-bigtesty-tools:buildcache,mode=max"]
}
