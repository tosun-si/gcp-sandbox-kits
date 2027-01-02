variable "project_id" {
  description = "Google Cloud project of the sandbox resources."
  type        = string
}

variable "developer" {
  description = "IAM member allowed to mint the service account tokens with gsk, e.g. user:me@example.com."
  type        = string
}

variable "name" {
  description = "Prefix of the resource names."
  type        = string
  default     = "sandbox-agent"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,22}[a-z0-9]$", var.name))
    error_message = "6 to 24 lowercase letters, digits or hyphens, starting with a letter (a service account id)."
  }
}

variable "location" {
  description = "Location of the datasets and the bucket."
  type        = string
  default     = "EU"
}

variable "scratch_table_expiration_days" {
  description = "Tables of the scratch dataset are deleted after this many days."
  type        = number
  default     = 7
}

variable "gcs_data_access_logs" {
  description = "Turn on the Cloud Storage Data Access audit logs of the project, so that gsk audit shows object reads and writes. Replaces the project's existing audit config for storage.googleapis.com."
  type        = bool
  default     = false
}

variable "bigtesty" {
  description = "Create the service account of the bigtesty-tools kit, which creates and deletes the ephemeral datasets of the tests."
  type        = bool
  default     = false
}
