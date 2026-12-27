locals {
  services = toset(["api", "bot"])

  # Each service gets only the table operations it uses
  table_permissions = {
    bot = [
      { actions = ["dynamodb:PutItem"], arn = aws_dynamodb_table.events.arn },
      {
        actions = ["dynamodb:PutItem", "dynamodb:DeleteItem", "dynamodb:Scan"]
        arn     = aws_dynamodb_table.guilds.arn
      },
    ]
    api = [
      {
        actions = ["dynamodb:Query", "dynamodb:GetItem", "dynamodb:UpdateItem"]
        arn     = aws_dynamodb_table.events.arn
      },
      { actions = ["dynamodb:Scan"], arn = aws_dynamodb_table.guilds.arn },
    ]
  }
}

data "aws_iam_policy_document" "ecs_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# Execution role: used by ECS to pull the image, write logs and inject secrets
resource "aws_iam_role" "execution" {
  name               = "${var.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "read_secret" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.app.arn]
  }
}

resource "aws_iam_role_policy" "execution_secret" {
  name   = "read-app-secret"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.read_secret.json
}

# Task roles: what the application code itself may do
resource "aws_iam_role" "task" {
  for_each           = local.services
  name               = "${var.name}-${each.key}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

data "aws_iam_policy_document" "task" {
  for_each = local.services

  dynamic "statement" {
    for_each = local.table_permissions[each.key]
    content {
      actions   = statement.value.actions
      resources = [statement.value.arn]
    }
  }
}

resource "aws_iam_role_policy" "task" {
  for_each = local.services
  name     = "tables"
  role     = aws_iam_role.task[each.key].id
  policy   = data.aws_iam_policy_document.task[each.key].json
}
