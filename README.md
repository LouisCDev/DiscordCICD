# Join Watch

**Real-time new-member screening for Discord, running on AWS.**

A bot scores every person who joins a server, and a React panel shows them live, so moderators can
spot suspicious accounts and raids and act in one click.

**[Try the simulation](https://louiscdev.github.io/DiscordCICD/demo/)** (invented data, nothing to
sign in to) · [Architecture](docs/ARCHITECTURE.md) · [Setup guide](docs/SETUP.md)

![Join Watch panel during a simulated raid](docs/images/panel-raid.png)

## The problem

Raid and scam accounts tend to look alike: hours old, no avatar, names like "Free Nitro", and many
arriving at once. Discord shows a moderator a join message, but not those signals side by side.

## What it does

- **Scores each join** from 0 to 100 and explains why, using account age, avatar, name patterns,
  Discord's spammer flag and join bursts.
- **Streams joins to the panel** within a few seconds using server-sent events.
- **Lets moderators kick, ban or time out** from the panel. Nothing is actioned automatically.
- **Signs in with Discord**, and only shows servers you have permission to manage.

## Status

Previously deployed to AWS and verified; the infrastructure is currently shut down to avoid cost.
The [simulation](https://louiscdev.github.io/DiscordCICD/demo/) runs in the browser with invented data.

## Architecture

![AWS architecture](docs/images/architecture.png)

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, served from S3 through CloudFront |
| Backend | Python: FastAPI and discord.py, one container image |
| Compute | ECS Fargate (separate `api` and `bot` services), images in ECR |
| Data | DynamoDB with automatic expiry |
| Network | VPC, internal ALB behind a CloudFront VPC origin; tasks accept no inbound internet traffic |
| Infrastructure | Terraform with remote state in S3 |
| CI/CD | GitHub Actions, signing in to AWS with OIDC |
| Security and operations | IAM, Secrets Manager, CloudWatch, SNS |

## Engineering decisions

- **No stored AWS keys.** GitHub Actions receives short-lived credentials through OIDC, limited to
  one repository and environment.
- **Nothing exposed that does not need to be.** The load balancer is internal, security groups let
  nothing in from the internet, and secrets never enter Terraform state.
- **Network cost is a choice.** By default the tasks run in public subnets with public IPs for
  outbound access. `task_network = "nat"` moves them to private subnets behind a NAT gateway.
- **Moderation cannot be used to escalate.** Discord only sees the bot's token, so the API itself
  re-checks the moderator's permissions and role rank before every action.
- **Separate bot and API.** They share only the database, so either can be redeployed alone.
- **Built for bursts.** The live stream reads every page of results, so a raid does not stall it.

## Problems solved during deployment

| Symptom | Cause | Fix |
| --- | --- | --- |
| CloudFront VPC origin failed to create | The AWS account had VPC Block Public Access turned on | Added scoped, opt-in subnet exclusions in Terraform |
| Tasks still could not reach Secrets Manager | Outbound-only exclusions do nothing when the block mode is ingress-only | Moved the tasks to private subnets behind a NAT gateway, keeping the guardrail on |
| GitHub Actions could not assume the AWS role | The repository's OIDC subject included numeric owner and repo IDs | Found the real value in CloudTrail and matched it in the trust policy |
| ECS "invalid identifier" during deploy | A trailing line break in a GitHub variable | Re-entered the value |

## Trade-offs and next steps

- The estimated cost is about $45 a month by default, or $75 with the NAT gateway. The single bot
  task is not highly available in either case.
- Joins that happen while the bot restarts are not recorded.
- Possible additions: a custom domain, a NAT gateway per zone, alerts into a Discord channel and
  tunable risk rules per server.

## Repository

```
backend/    Bot, API and tests
frontend/   React panel, and demo/ for the simulation
infra/      Terraform
.github/    CI and deploy workflows
docs/       Architecture, setup guide, diagram and simulation
```

*Tools: Claude Code was used as an AI coding assistant.*
