locals {
  # Placeholder tag. The deploy workflow registers new revisions with the real image.
  image = "${aws_ecr_repository.backend.repository_url}:bootstrap"

  environment = [
    { name = "AWS_REGION", value = var.region },
    { name = "EVENTS_TABLE", value = aws_dynamodb_table.events.name },
    { name = "GUILDS_TABLE", value = aws_dynamodb_table.guilds.name },
    { name = "RETENTION_DAYS", value = tostring(var.retention_days) },
  ]

  secret = {
    for key in ["DISCORD_BOT_TOKEN", "DISCORD_CLIENT_SECRET", "SESSION_SECRET"] :
    key => { name = key, valueFrom = "${aws_secretsmanager_secret.app.arn}:${key}::" }
  }

  containers = {
    api = {
      name         = "api"
      image        = local.image
      essential    = true
      portMappings = [{ containerPort = 8000, protocol = "tcp" }]
      environment = concat(local.environment, [
        { name = "DISCORD_CLIENT_ID", value = var.discord_client_id },
        { name = "PUBLIC_URL", value = "https://${aws_cloudfront_distribution.panel.domain_name}" },
      ])
      secrets          = values(local.secret)
      logConfiguration = local.logging["api"]
    }
    bot = {
      name        = "bot"
      image       = local.image
      essential   = true
      command     = ["python", "-m", "app.bot.main"]
      environment = local.environment
      secrets     = [local.secret["DISCORD_BOT_TOKEN"]]
      healthCheck = {
        command     = ["CMD", "python", "-m", "app.bot.healthcheck"]
        interval    = 30
        timeout     = 10
        retries     = 3
        startPeriod = 60
      }
      logConfiguration = local.logging["bot"]
    }
  }

  logging = {
    for service in local.services : service => {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.service[service].name
        awslogs-region        = var.region
        awslogs-stream-prefix = service
      }
    }
  }
}

resource "aws_cloudwatch_log_group" "service" {
  for_each          = local.services
  name              = "/ecs/${var.name}/${each.key}"
  retention_in_days = 14
}

resource "aws_ecs_cluster" "main" {
  name = var.name
}

resource "aws_ecs_task_definition" "service" {
  for_each                 = local.services
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task[each.key].arn
  container_definitions    = jsonencode([local.containers[each.key]])

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
}

resource "aws_ecs_service" "api" {
  name            = "api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.service["api"].arn
  desired_count   = var.api_desired_count
  launch_type     = "FARGATE"

  health_check_grace_period_seconds = 30

  network_configuration {
    subnets          = local.task_subnets
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = !local.use_nat
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.api.arn
    container_name   = "api"
    container_port   = 8000
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle {
    ignore_changes = [task_definition] # managed by the deploy workflow
  }

  depends_on = [
    aws_lb_listener.api,
    aws_route_table_association.public,
    aws_vpc_block_public_access_exclusion.tasks,
    aws_route_table_association.app,
  ]
}

resource "aws_ecs_service" "bot" {
  name            = "bot"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.service["bot"].arn
  desired_count   = 1
  launch_type     = "FARGATE"

  # Never run two bots at once, or every join would be recorded twice
  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  network_configuration {
    subnets          = local.task_subnets
    security_groups  = [aws_security_group.bot.id]
    assign_public_ip = !local.use_nat
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle {
    ignore_changes = [task_definition]
  }

  depends_on = [
    aws_route_table_association.public,
    aws_vpc_block_public_access_exclusion.tasks,
    aws_route_table_association.app,
  ]
}
