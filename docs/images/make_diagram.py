"""Draws docs/images/architecture.svg using the AWS icons from the `diagrams` package.

    pip install --no-deps diagrams
    python make_diagram.py
"""

import base64
from importlib.util import find_spec
from pathlib import Path

ICONS = Path(find_spec("diagrams").origin).parent.parent / "resources"
WIDTH, HEIGHT = 1600, 1040
parts: list[str] = []


def box(x, y, w, h, title, color, fill="none", dash="", indent=14):
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
        f'stroke="{color}" stroke-width="2" stroke-dasharray="{dash}"/>'
        f'<text x="{x + indent}" y="{y + 24}" font-size="15" font-weight="700" fill="{color}">{title}</text>'
    )


def icon(cx, cy, path, *labels, size=64):
    data = base64.b64encode((ICONS / path).read_bytes()).decode()
    parts.append(
        f'<image x="{cx - size / 2}" y="{cy - size / 2}" width="{size}" height="{size}" '
        f'href="data:image/png;base64,{data}"/>'
    )
    for n, label in enumerate(labels):
        style = 'font-weight="600"' if n == 0 else 'fill="#5f6b7a"'
        text(cx, cy + size / 2 + 17 + n * 16, label, 13, style)


def text(x, y, value, size=12, style='fill="#37475a"', anchor="middle"):
    # The white outline keeps labels readable where they cross a line
    parts.append(
        f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" {style} '
        f'stroke="white" stroke-width="4" paint-order="stroke">{value}</text>'
    )


def arrow(*points, dash=False, both=False):
    path = " ".join(f"{x},{y}" for x, y in points)
    style = 'stroke-dasharray="6 5"' if dash else ""
    start = 'marker-start="url(#head)"' if both else ""
    parts.append(
        f'<polyline points="{path}" fill="none" stroke="#37475a" stroke-width="1.8" '
        f'{style} {start} marker-end="url(#head)"/>'
    )


# Containers
text(40, 42, "Join Watch: AWS architecture", 24, 'font-weight="700" fill="#232f3e"', "start")
box(240, 160, 1340, 840, "AWS Cloud  |  us-east-1", "#232f3e")
box(480, 205, 820, 765, "VPC 10.20.0.0/16  |  2 Availability Zones", "#8c4fff")
box(510, 250, 210, 210, "Private subnets", "#00a4a6", "#e6f6f7")
box(790, 250, 480, 450, "Private subnets: ECS Fargate", "#00a4a6", "#e6f6f7")
box(790, 730, 480, 220, "Public subnets", "#7aa116", "#f2f6e8", indent=340)

# Outside AWS
icon(90, 340, "aws/general/users.png", "Moderators")
icon(90, 830, "saas/chat/discord.png", "Discord", "gateway + REST API")
icon(1040, 80, "onprem/iac/terraform.png", "Terraform", size=54)
icon(1430, 80, "onprem/ci/github-actions.png", "GitHub Actions", size=54)

# Edge
icon(360, 340, "aws/network/cloudfront.png", "CloudFront", "HTTPS")
icon(360, 560, "aws/storage/simple-storage-service-s3.png", "S3", "React panel")

# VPC
icon(615, 340, "aws/network/elb-application-load-balancer.png", "Internal ALB")
icon(900, 340, "aws/compute/fargate.png", "api service", "FastAPI")
icon(900, 580, "aws/compute/fargate.png", "bot service", "discord.py")
icon(900, 830, "aws/network/nat-gateway.png", "NAT gateway", "outbound only")
icon(615, 830, "aws/network/internet-gateway.png", "Internet gateway")

# Regional services
icon(1440, 270, "aws/compute/ec2-container-registry.png", "ECR", "container image")
icon(1440, 450, "aws/database/dynamodb.png", "DynamoDB", "join events, servers")
icon(1440, 620, "aws/security/secrets-manager.png", "Secrets Manager", "token, OAuth secret")
icon(1440, 780, "aws/management/cloudwatch.png", "CloudWatch", "logs, alarms")
icon(1440, 920, "aws/integration/simple-notification-service-sns.png", "SNS", "notifications", size=54)

# Request path
arrow((125, 340), (322, 340))
text(225, 330, "HTTPS")
arrow((360, 415), (360, 522))
text(368, 470, "/*", anchor="start")
arrow((396, 340), (577, 340))
text(465, 330, "/api/*  VPC origin")
arrow((651, 340), (862, 340))
text(755, 330, "port 8000")

# Data
arrow((938, 340), (1180, 340), (1180, 445), (1400, 445))
text(1180, 395, "read + live stream")
arrow((938, 580), (1180, 580), (1180, 465), (1400, 465))
text(1180, 540, "write joins")

# Outbound to Discord
arrow((862, 370), (820, 370), (820, 815), (862, 815))
arrow((868, 610), (840, 640), (840, 790))
arrow((862, 840), (652, 840))
arrow((578, 840), (135, 840), both=True)
text(360, 828, "member joins, permission checks,")
text(360, 860, "kick / ban / timeout")

# Platform services
arrow((1400, 270), (1272, 270), dash=True)
text(1340, 260, "pull image")
arrow((1400, 620), (1272, 620), dash=True)
text(1340, 610, "inject secrets")
arrow((1270, 680), (1330, 680), (1330, 780), (1400, 780), dash=True)
text(1335, 735, "logs + metrics")
arrow((1440, 850), (1440, 885), dash=True)

# Delivery
arrow((1430, 140), (1430, 230))
text(1422, 150, "push image, deploy (OIDC)", anchor="end")
arrow((1040, 130), (1040, 158))
text(1052, 148, "provisions everything", anchor="start")

text(
    40,
    1028,
    "Lines to regional services show logical flow. On the network, task traffic leaves through the NAT gateway.",
    12,
    'fill="#5f6b7a"',
    "start",
)

svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
    f'viewBox="0 0 {WIDTH} {HEIGHT}" font-family="Segoe UI, Helvetica, Arial, sans-serif">'
    '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
    'markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#37475a"/>'
    "</marker></defs>"
    f'<rect width="{WIDTH}" height="{HEIGHT}" fill="white"/>' + "".join(parts) + "</svg>"
)
Path(__file__).with_name("architecture.svg").write_text(svg, encoding="utf-8")
