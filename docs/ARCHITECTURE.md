# Architecture

```mermaid
flowchart LR
    D[Discord]
    B([Moderator's browser])
    subgraph AWS["AWS (us-east-1)"]
        CF[CloudFront<br/>HTTPS]
        S3[(S3<br/>React build)]
        subgraph VPC
            ALB[Internal ALB<br/>private subnets]
            API[ECS Fargate: api<br/>FastAPI]
            BOT[ECS Fargate: bot<br/>discord.py]
        end
        DB[(DynamoDB<br/>events, guilds)]
        SM[Secrets Manager]
        ECR[ECR]
    end
    D -- member join, gateway --> BOT
    BOT --> DB
    B --> CF
    CF -- "/*" --> S3
    CF -- "/api/*, VPC origin" --> ALB --> API
    API --> DB
    API -- "OAuth2, permission checks, kick/ban/timeout" --> D
    SM -.-> BOT & API
    ECR -.-> BOT & API
```

## Flow of a join

1. Discord sends `GUILD_MEMBER_ADD` to the bot over its gateway connection.
2. The bot scores the member and writes one item to the `events` table.
3. Each open panel holds a server-sent events stream. The API polls the table every 2 seconds
   and pushes new items, so a join appears within a few seconds.

The bot and API share only the database, so either can be redeployed without the other.

## Risk score (0-100)

| Signal | Points |
| --- | --- |
| Account younger than 1 / 7 / 30 / 90 days | 50 / 35 / 20 / 10 |
| Flagged by Discord as a likely spammer | 60 |
| Name contains a link or invite | 30 |
| Unverified bot account | 30 |
| 5 or more joins within 60 seconds | 25 |
| Name contains a word scammers often use | 20 |
| Default avatar | 15 |
| Long run of digits in the username | 10 |

Low is under 30, medium 30-59, high 60 and above. Tune it in `backend/app/risk.py`.
It is a hint for a human moderator; nothing is actioned automatically.

## Security

- **Sign-in:** Discord OAuth2 with a `state` check. The session is a signed, HttpOnly, Secure,
  SameSite=Lax cookie lasting 8 hours.
- **Viewing:** requires Manage Server (or Administrator, or ownership), checked against Discord on
  every request with a 30 second cache.
- **Moderating:** permissions are re-read without cache. The user needs the matching permission
  and a higher role than the target. The owner, yourself and the bot cannot be targeted. This
  matters because Discord only sees the bot's token.
- **CSRF:** state-changing requests need a custom header and a matching Origin.
- **Network:** the load balancer is internal and reachable only through CloudFront. Tasks have
  public IPs for outbound traffic, but their security groups accept nothing from the internet.
  CloudFront to the load balancer is HTTP over AWS's private network.
- **Secrets:** kept in Secrets Manager and never written to Terraform state.
- **IAM:** separate task roles for bot and API. GitHub uses OIDC with a role limited to deploying.

## Data

| Table | Key | Contents |
| --- | --- | --- |
| `events` | `guild_id`, `event_id` (time + user) | member details, score, reasons, actions. Expires after `retention_days` |
| `guilds` | `guild_id` | name and icon of servers the bot is in |

The events table holds personal data about Discord users. Keep retention short.

## Known limits

- Joins that happen while the bot is restarting (about a minute during a deploy) are not recorded.
- One bot task, without sharding. Discord requires sharding at 2,500 servers.
- The join-burst counter is in memory and resets on restart.
- Servers added after you sign in appear after signing out and in again.

## Approximate monthly cost

| Item | USD |
| --- | --- |
| 2 Fargate tasks (0.25 vCPU, 0.5 GB) | 18 |
| Application Load Balancer | 17 or more |
| 2 public IPv4 addresses | 7 |
| Secrets Manager, ECR, logs, DynamoDB, S3, CloudFront at low traffic | 1-5 |
| **Total** | **about 45** |
