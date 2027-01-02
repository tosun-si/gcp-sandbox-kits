# The least-privilege setup of a sandbox: a dedicated service account that reads one dataset, writes a scratch
# dataset whose tables expire, and reads or writes a bucket that gsk downscopes to a prefix per profile.

locals {
  dataset_prefix = replace(var.name, "-", "_")
  sa_member      = "serviceAccount:${google_service_account.sandbox.email}"
}

resource "google_project_service" "apis" {
  for_each = toset(["bigquery.googleapis.com", "iamcredentials.googleapis.com", "logging.googleapis.com", "storage.googleapis.com", "sts.googleapis.com"])

  service            = each.value
  disable_on_destroy = false
}

resource "google_service_account" "sandbox" {
  account_id   = var.name
  display_name = "Docker Sandbox agent"
  description  = "Identity of the coding agents running in Docker Sandboxes; tokens minted by gsk on the host."
}

# gsk impersonates the service account: no key is ever created.
resource "google_service_account_iam_member" "developer_token_creator" {
  service_account_id = google_service_account.sandbox.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.developer
}

resource "google_project_iam_member" "sandbox_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = local.sa_member
}

resource "google_bigquery_dataset" "readonly" {
  dataset_id  = "${local.dataset_prefix}_ro"
  location    = var.location
  description = "Data the sandbox agent reads and never changes."

  depends_on = [google_project_service.apis]
}

resource "google_bigquery_dataset_iam_member" "readonly_viewer" {
  dataset_id = google_bigquery_dataset.readonly.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = local.sa_member
}

resource "google_bigquery_dataset" "scratch" {
  dataset_id                  = "${local.dataset_prefix}_scratch"
  location                    = var.location
  description                 = "Tables the sandbox agent creates; they expire."
  default_table_expiration_ms = var.scratch_table_expiration_days * 24 * 60 * 60 * 1000

  depends_on = [google_project_service.apis]
}

resource "google_bigquery_dataset_iam_member" "scratch_editor" {
  dataset_id = google_bigquery_dataset.scratch.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = local.sa_member
}

resource "google_storage_bucket" "sandbox" {
  name                        = "${var.project_id}-${var.name}"
  location                    = var.location
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  depends_on = [google_project_service.apis]
}

# The widest role a profile may need on the bucket: each gsk profile narrows it to a prefix and a role with
# Credential Access Boundaries, which can only remove permissions.
resource "google_storage_bucket_iam_member" "sandbox_object_admin" {
  bucket = google_storage_bucket.sandbox.name
  role   = "roles/storage.objectAdmin"
  member = local.sa_member
}

# `gsk audit` reads what the agent did from the Cloud Audit Logs; the Data Access logs are private logs.
resource "google_project_iam_member" "developer_private_log_viewer" {
  project = var.project_id
  role    = "roles/logging.privateLogViewer"
  member  = var.developer
}

# BigQuery writes its Data Access logs by default, Cloud Storage does not. This config is authoritative for
# storage.googleapis.com on the whole project, so it is off unless asked for.
resource "google_project_iam_audit_config" "storage_data_access" {
  count = var.gcs_data_access_logs ? 1 : 0

  project = var.project_id
  service = "storage.googleapis.com"

  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

# BigTesty (bigtesty-tools kit): a service account of its own, which creates the ephemeral datasets of the tests and,
# as their creator, owns and deletes them. roles/bigquery.user reads no table it did not create.
resource "google_service_account" "bigtesty" {
  count = var.bigtesty ? 1 : 0

  account_id   = "${var.name}-bt"
  display_name = "Docker Sandbox agent for BigTesty"
  description  = "Identity of the coding agents running BigTesty in Docker Sandboxes; tokens minted by gsk on the host."
}

resource "google_service_account_iam_member" "bigtesty_developer_token_creator" {
  count = var.bigtesty ? 1 : 0

  service_account_id = google_service_account.bigtesty[0].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.developer
}

resource "google_project_iam_member" "bigtesty_bigquery_user" {
  count = var.bigtesty ? 1 : 0

  project = var.project_id
  role    = "roles/bigquery.user"
  member  = "serviceAccount:${google_service_account.bigtesty[0].email}"
}
