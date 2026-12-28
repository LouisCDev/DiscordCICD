# No NAT gateway, to keep costs down:
#  - tasks run in public subnets (for outbound access to Discord) but accept no internet traffic
#  - the load balancer is internal, reachable only through a CloudFront VPC origin

data "aws_availability_zones" "available" {
  state = "available"
  # CloudFront VPC origins are not supported in this us-east-1 zone
  exclude_zone_ids = ["use1-az3"]
}

resource "aws_vpc" "main" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_hostnames = true
  tags                 = { Name = var.name }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
}

resource "aws_subnet" "public" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(aws_vpc.main.cidr_block, 8, count.index)
  availability_zone = data.aws_availability_zones.available.names[count.index]
  tags              = { Name = "${var.name}-public-${count.index}" }
}

resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(aws_vpc.main.cidr_block, 8, count.index + 10)
  availability_zone = data.aws_availability_zones.available.names[count.index]
  tags              = { Name = "${var.name}-private-${count.index}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "alb" {
  name_prefix = "${var.name}-alb-"
  description = "Internal ALB, reachable from CloudFront only"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "api" {
  name_prefix = "${var.name}-api-"
  description = "API tasks"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "bot" {
  name_prefix = "${var.name}-bot-"
  description = "Bot task, outbound only"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "alb_from_cloudfront" {
  security_group_id = aws_security_group.alb.id
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
}

resource "aws_vpc_security_group_egress_rule" "alb_to_api" {
  security_group_id            = aws_security_group.alb.id
  referenced_security_group_id = aws_security_group.api.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_ingress_rule" "api_from_alb" {
  security_group_id            = aws_security_group.api.id
  referenced_security_group_id = aws_security_group.alb.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_egress_rule" "tasks_out" {
  for_each          = { api = aws_security_group.api.id, bot = aws_security_group.bot.id }
  security_group_id = each.value
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

# Only for accounts with VPC Block Public Access turned on. The account setting stays as it is.

# Egress-only exclusions take effect only when Block Public Access is in bidirectional mode.
# In ingress-only mode use task_network = "public-bidirectional" or "nat".
resource "aws_vpc_block_public_access_exclusion" "tasks" {
  count                           = var.create_bpa_exclusions && !local.use_nat ? 2 : 0
  subnet_id                       = aws_subnet.public[count.index].id
  internet_gateway_exclusion_mode = var.task_network == "public-bidirectional" ? "allow-bidirectional" : "allow-egress"
}

# CloudFront VPC origins need this on the load balancer subnets. They have no internet route.
resource "aws_vpc_block_public_access_exclusion" "alb" {
  count                           = var.create_bpa_exclusions ? 2 : 0
  subnet_id                       = aws_subnet.private[count.index].id
  internet_gateway_exclusion_mode = "allow-bidirectional"
}
# NAT option: tasks move to private subnets with no public IPs
locals {
  use_nat      = var.task_network == "nat"
  task_subnets = local.use_nat ? aws_subnet.app[*].id : aws_subnet.public[*].id
}

resource "aws_subnet" "app" {
  count             = local.use_nat ? 2 : 0
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(aws_vpc.main.cidr_block, 8, count.index + 20)
  availability_zone = data.aws_availability_zones.available.names[count.index]
  tags              = { Name = "${var.name}-app-${count.index}" }
}

resource "aws_eip" "nat" {
  count  = local.use_nat ? 1 : 0
  domain = "vpc"
}

resource "aws_nat_gateway" "main" {
  count         = local.use_nat ? 1 : 0
  allocation_id = aws_eip.nat[0].id
  subnet_id     = aws_subnet.public[0].id
  depends_on    = [aws_internet_gateway.main]
}

resource "aws_route_table" "app" {
  count  = local.use_nat ? 1 : 0
  vpc_id = aws_vpc.main.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main[0].id
  }
}

resource "aws_route_table_association" "app" {
  count          = local.use_nat ? 2 : 0
  subnet_id      = aws_subnet.app[count.index].id
  route_table_id = aws_route_table.app[0].id
}