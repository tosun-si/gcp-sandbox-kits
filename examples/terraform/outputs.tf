output "service_account" {
  description = "Service account of the sandbox agent."
  value       = google_service_account.sandbox.email
}

output "readonly_dataset" {
  description = "Dataset the agent reads."
  value       = google_bigquery_dataset.readonly.dataset_id
}

output "scratch_dataset" {
  description = "Dataset the agent writes, tables expiring."
  value       = google_bigquery_dataset.scratch.dataset_id
}

output "bucket" {
  description = "Bucket of the agent, downscoped per gsk profile."
  value       = google_storage_bucket.sandbox.name
}

output "gsk_profile_add" {
  description = "Command creating a gsk profile that reads data/ and writes out/ in the bucket."
  value = join(" ", [
    "gsk profile add ${var.name} --sa ${google_service_account.sandbox.email}",
    "--gcs-boundary 'gs://${google_storage_bucket.sandbox.name}/data/:roles/storage.objectViewer'",
    "--gcs-boundary 'gs://${google_storage_bucket.sandbox.name}/out/:roles/storage.objectAdmin'",
  ])
}

output "gsk_profile_add_bigtesty" {
  description = "Command creating the gsk profile of the bigtesty-tools kit, when bigtesty is on."
  value       = var.bigtesty ? "gsk profile add ${var.name}-bt --sa ${google_service_account.bigtesty[0].email}" : null
}
