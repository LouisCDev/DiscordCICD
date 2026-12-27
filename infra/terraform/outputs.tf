output "panel_url" {
  value = "https://${aws_cloudfront_distribution.panel.domain_name}"
}

output "discord_redirect_url" {
  description = "Add this under OAuth2 > Redirects in the Discord developer portal"
  value       = "https://${aws_cloudfront_distribution.panel.domain_name}/api/auth/callback"
}

output "secret_name" {
  value = aws_secretsmanager_secret.app.name
}

output "github_variables" {
  description = "Create these as GitHub Actions repository variables"
  value = {
    AWS_REGION      = var.region
    AWS_ROLE_ARN    = local.github_enabled ? aws_iam_role.github[0].arn : ""
    PROJECT_NAME    = var.name
    ECR_REPOSITORY  = aws_ecr_repository.backend.repository_url
    WEB_BUCKET      = aws_s3_bucket.web.bucket
    DISTRIBUTION_ID = aws_cloudfront_distribution.panel.id
  }
}
