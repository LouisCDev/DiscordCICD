variable "name" {
  description = "Prefix for resource names"
  type        = string
  default     = "join-watch"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "discord_client_id" {
  description = "Application ID from the Discord developer portal (not a secret)"
  type        = string

  validation {
    condition     = can(regex("^[0-9]{15,21}$", var.discord_client_id))
    error_message = "discord_client_id must be the numeric Application ID."
  }
}

variable "api_desired_count" {
  type    = number
  default = 1
}

variable "retention_days" {
  description = "How long join events are kept"
  type        = number
  default     = 30
}

variable "github_repository" {
  description = "Repo allowed to deploy, as it appears in GitHub's OIDC subject: owner/repo, or owner@id/repo@id on newer repositories. Empty disables it."
  type        = string
  default     = ""
}

variable "create_github_oidc_provider" {
  description = "Set to false if this AWS account already has the GitHub OIDC provider"
  type        = bool
  default     = true
}

variable "alarm_email" {
  description = "Email address for alarms. Empty disables notifications."
  type        = string
  default     = ""
}

variable "create_bpa_exclusions" {
  description = "Set to true if VPC Block Public Access is on. Exempts this project's subnets only."
  type        = bool
  default     = false
}
variable "task_network" {
  description = <<-EOT
    How the bot and API reach the internet:
    "public"               public IPs (the default, for accounts without Block Public Access)
    "public-bidirectional" public IPs, task subnets fully exempt from Block Public Access
    "nat"                  private subnets behind a NAT gateway (extra monthly cost)
  EOT
  type        = string
  default     = "public"

  validation {
    condition     = contains(["public", "public-bidirectional", "nat"], var.task_network)
    error_message = "task_network must be public, public-bidirectional or nat."
  }
}